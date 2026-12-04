# -*- coding: utf-8 -*-
"""Authorization fence for TMS writes and reads.

Does not change AND / OR / contradict / SCC. Callers snapshot engine beliefs
and restore them when this fence rejects a commit.
"""

from __future__ import annotations

import json
from typing import Any

from cognitive_memory.judgment.truth_value import TruthValue


class TmsAuthzError(Exception):
    def __init__(self, code: str, *, status: int = 403) -> None:
        self.code = code
        self.status = status
        super().__init__(code)


_NODE_TABLES = ("claims", "evidences", "knowledge_nodes", "memories")
_TRUE_EVIDENCE = {"valid", "supports"}
_FALSE_EVIDENCE = {"revoked", "invalidated", "expired", "rejected", "contradicts"}
_FALSE_CLAIM = {"rejected", "retracted", "disputed"}


def outside_home_bank(db: Any, node_id: str, home_bank_id: str | None) -> bool:
    """True when the node is stored in a bank other than the one being committed."""
    if not home_bank_id:
        return False
    banks = node_banks(db, node_id)
    return bool(banks) and banks != [home_bank_id]


def node_banks(db: Any, node_id: str) -> list[str]:
    """Banks that already own this id. Empty if the id is not a stored object."""
    found: list[str] = []
    with db.exclusive() as conn:
        for table in _NODE_TABLES:
            columns = [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]
            if "id" not in columns or "bank_id" not in columns:
                continue
            row = conn.execute(
                f"SELECT bank_id FROM {table} WHERE id=?",
                (node_id,),
            ).fetchone()
            if row is None:
                continue
            bank = str(row["bank_id"] or "")
            if bank and bank not in found:
                found.append(bank)
    return found


def sense_now_review_hold(db: Any, node_ids: list[str], *, dependent: bool = False) -> bool:
    if not node_ids:
        return False
    with db.exclusive() as conn:
        if db.startup_read_only and not conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='view' AND name='sn_held_claims'"
        ).fetchone():
            return False
        if not dependent:
            return bool(conn.execute(
                "SELECT 1 FROM sn_held_claims WHERE claim_id IN (SELECT value FROM json_each(?)) LIMIT 1",
                (json.dumps(node_ids),),
            ).fetchone())
        return bool(conn.execute("""
            WITH RECURSIVE review(node_id,bank_id) AS (
                SELECT claim_id,bank_id FROM sn_held_claims
                UNION
                SELECT j.conclusion_id,r.bank_id FROM review r
                JOIN tms_justifications j ON j.home_bank_id=r.bank_id AND j.valid=1 AND j.kind<>'contradict'
                JOIN json_each(j.premises_json) AS p ON p.value=r.node_id
            )
            SELECT 1 FROM review WHERE node_id IN (SELECT value FROM json_each(?)) LIMIT 1
        """, (json.dumps(node_ids),)).fetchone())


def observed_premise_truth(db: Any, premise_id: str) -> TruthValue | None:
    """Truth taken from the stored object. Unknown ids are not invented as true."""
    if sense_now_review_hold(db, [premise_id]):
        return TruthValue.FALSE
    with db.exclusive() as conn:
        ev = conn.execute(
            "SELECT validation_state FROM evidences WHERE id=?",
            (premise_id,),
        ).fetchone()
        if ev is not None:
            state = str(ev["validation_state"] or "")
            if state in _TRUE_EVIDENCE:
                return TruthValue.TRUE
            if state in _FALSE_EVIDENCE:
                return TruthValue.FALSE
            return TruthValue.UNKNOWN
        claim = conn.execute(
            "SELECT lifecycle FROM claims WHERE id=?",
            (premise_id,),
        ).fetchone()
    if claim is None:
        return None
    life = str(claim["lifecycle"] or "")
    if life == "verified":
        return TruthValue.TRUE
    if life in _FALSE_CLAIM:
        return TruthValue.FALSE
    return TruthValue.UNKNOWN


def _grant(db: Any, access: Any):
    from cognitive_memory.identity.grants import get_grant_by_id

    grant_id = getattr(access, "grant_id", None)
    if not grant_id:
        return None
    return get_grant_by_id(db, grant_id)


def read_blocked(db: Any, access: Any) -> str | None:
    """Return a reason code when this principal must not receive a stored IN."""
    if getattr(access, "is_node_admin", False):
        return None
    grant = _grant(db, access)
    if grant is None or not grant.is_active():
        return "authz_revoked"
    if getattr(access, "actor_id", None) and grant.agent_id != access.actor_id:
        return "authz_revoked"
    if "memory.read" not in grant.permissions and "memory.write" not in grant.permissions:
        return "not_authorized"
    allowed = set(grant.banks)
    requested = {str(b) for b in (getattr(access, "banks", None) or [])}
    if requested and not requested <= allowed:
        return "authz_revoked"
    return None


def assert_propagate_allowed(
    db: Any,
    access: Any,
    seed_ids: list[str],
    *,
    home_bank_id: str,
    authz_revision: str | None,
) -> str:
    """Check principal, bank, object ownership, and grant revision. Returns the bound revision."""
    home = str(home_bank_id or "").strip()
    if not home:
        raise TmsAuthzError("bank_required", status=422)
    if not seed_ids:
        raise TmsAuthzError("seed_required", status=422)

    bound = authz_revision or ""
    if not getattr(access, "is_node_admin", False):
        grant = _grant(db, access)
        if grant is None or not grant.is_active() or grant.agent_id != getattr(access, "actor_id", None):
            raise TmsAuthzError("authz_revoked")
        if "memory.write" not in grant.permissions:
            raise TmsAuthzError("not_authorized")
        if home not in set(grant.banks):
            raise TmsAuthzError("bank_forbidden")
        current = int(getattr(grant, "revision", 0) or 0)
        if current < 1:
            raise TmsAuthzError("authz_revision_invalid", status=409)
        if authz_revision is None:
            bound = str(current)
        else:
            presented = str(authz_revision).strip()
            # A timestamp is not a revision. Mismatch is rejected, not coerced.
            if presented != str(current):
                raise TmsAuthzError("authz_stale", status=409)
            bound = presented
    elif str(authz_revision or "").strip():
        presented = str(authz_revision).strip()
        if not presented.isdigit() or presented.startswith("0"):
            raise TmsAuthzError("authz_stale", status=409)
        bound = presented

    for seed in seed_ids:
        banks = node_banks(db, seed)
        if not banks:
            raise TmsAuthzError("node_unknown", status=404)
        if len(banks) != 1 or banks[0] != home:
            raise TmsAuthzError("bank_forbidden")
    return bound
