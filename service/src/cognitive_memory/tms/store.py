# -*- coding: utf-8 -*-
"""Optional SQLite persistence for TMS justifications / beliefs."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from cognitive_memory.judgment.truth_value import TruthValue
from cognitive_memory.storage.db import Database
from cognitive_memory.tms.authorize import (
    TmsAuthzError,
    assert_propagate_allowed,
    node_banks,
    observed_premise_truth,
    sense_now_review_hold,
    outside_home_bank,
    read_blocked,
)
from cognitive_memory.tms.engine import TruthMaintenanceEngine
from cognitive_memory.tms.models import Belief, BeliefStatus, Justification


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# Read-time certification budget. Exhaustion withholds IN; it does not persist OUT.
_FACT_CLOSURE_BUDGET = 64


class TmsStore:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.db.ensure_schema()
        # Propagation budget is per engine instance and includes persisted beliefs.
        self.engine = TruthMaintenanceEngine(max_nodes=100_000, max_depth=32)
        with db.exclusive() as conn:
            for row in conn.execute("SELECT * FROM tms_justifications"):
                just = Justification(
                    justification_id=row["id"], conclusion_id=row["conclusion_id"],
                    premises=json.loads(row["premises_json"]), kind=row["kind"],
                    valid=bool(row["valid"]), reason=row["reason"], actor=row["actor"],
                    metadata=json.loads(row["metadata_json"] or "{}"),
                )
                self.engine._justifications[just.justification_id] = just
                self.engine._by_conclusion[just.conclusion_id].append(just.justification_id)
                for premise in just.premises:
                    self.engine._by_premise[premise].append(just.justification_id)
            for row in conn.execute("SELECT * FROM tms_beliefs"):
                self.engine._belief[row["node_id"]] = BeliefStatus(row["status"])

    def _drop_foreign_beliefs(self, prior: dict[str, BeliefStatus], home_bank_id: str | None) -> None:
        for node_id in list(self.engine._belief):
            if not outside_home_bank(self.db, node_id, home_bank_id):
                continue
            if node_id in prior:
                self.engine._belief[node_id] = prior[node_id]
            else:
                self.engine._belief.pop(node_id, None)

    def _engine_snapshot(self) -> dict[str, Any]:
        return {
            "belief": dict(self.engine._belief),
            "premise": dict(self.engine._premise_truth),
            "valid": {jid: just.valid for jid, just in self.engine._justifications.items()},
        }

    def _restore_engine(self, snap: dict[str, Any], *, drop_ids: tuple[str, ...] = ()) -> None:
        self.engine._belief.clear()
        self.engine._belief.update(snap["belief"])
        self.engine._premise_truth.clear()
        self.engine._premise_truth.update(snap["premise"])
        for jid, valid in snap["valid"].items():
            just = self.engine._justifications.get(jid)
            if just is not None:
                just.valid = valid
        for jid in drop_ids:
            self._forget_justification(jid)

    def _forget_justification(self, justification_id: str) -> None:
        just = self.engine._justifications.pop(justification_id, None)
        if just is None:
            return
        conclusions = self.engine._by_conclusion.get(just.conclusion_id, [])
        if justification_id in conclusions:
            conclusions.remove(justification_id)
        for premise in just.premises:
            premises = self.engine._by_premise.get(premise, [])
            if justification_id in premises:
                premises.remove(justification_id)

    def _commit_together(
        self,
        justifications: list[Justification],
        beliefs: list[tuple[str, BeliefStatus, list[str]]],
    ) -> None:
        """One transaction. A failure rolls back every justification and belief in the batch."""
        with self.db.transaction():
            for just in justifications:
                self.persist_justification(just)
            for node_id, status, reasons in beliefs:
                self.persist_belief(node_id, status, reasons)

    def _support_certification(self, node_id: str, budget: list[int], stack: set[str]) -> str:
        """Whether this node's support can still certify a current fact.

        Returns holds, blocked, or incomplete. A false source anywhere in the
        support closure blocks that path. Running out of budget cannot certify IN.
        """
        if budget[0] <= 0:
            return "incomplete"
        budget[0] -= 1
        if node_id in stack:
            return "incomplete"
        stack.add(node_id)
        try:
            if observed_premise_truth(self.db, node_id) is TruthValue.FALSE:
                return "blocked"
            supports = [
                self.engine._justifications[jid]
                for jid in self.engine._by_conclusion.get(node_id, [])
                if self.engine._justifications[jid].valid
                and self.engine._justifications[jid].kind != "contradict"
            ]
            if not supports:
                if self.engine._premise_holds(node_id) is TruthValue.FALSE:
                    return "blocked"
                return "holds"
            held = False
            blocked = False
            incomplete = False
            for just in supports:
                if not just.premises:
                    held = True
                    continue
                path = "holds"
                for premise in just.premises:
                    state = self._support_certification(premise, budget, stack)
                    if state != "holds":
                        path = state
                        break
                if path == "holds" and self.engine._justification_holds(just):
                    held = True
                elif path == "incomplete":
                    incomplete = True
                elif path == "blocked":
                    blocked = True
            if held:
                return "holds"
            if incomplete:
                return "incomplete"
            if blocked:
                return "blocked"
            return "holds"
        finally:
            stack.remove(node_id)

    def _withhold_stale_verified_fact(self, node_id: str, belief: Belief) -> Belief:
        """A stored IN is not a current verified fact when its support rests on a false source.

        The check walks the support closure, not only the direct premises.
        It does not write a new terminal OUT. Successful derivations are unchanged.
        """
        if belief.status is not BeliefStatus.IN:
            return belief
        state = self._support_certification(node_id, [_FACT_CLOSURE_BUDGET], set())
        if state == "holds":
            return belief
        return Belief(
            node_id=node_id,
            status=BeliefStatus.UNKNOWN,
            supporting_justification_ids=[],
            reason_codes=["unknown", "evaluation_incomplete"],
        )

    def _source_home(self, node_id: str) -> str | None:
        banks = node_banks(self.db, node_id)
        if len(banks) == 1:
            return banks[0]
        return None

    def persist_justification(self, just: Justification) -> None:
        now = _now()
        home = self._source_home(just.conclusion_id)
        with self.db.transaction() as conn:
            columns = {row[1] for row in conn.execute("PRAGMA table_info(tms_justifications)")}
            if "home_bank_id" in columns:
                current = conn.execute(
                    "SELECT home_bank_id FROM tms_justifications WHERE id=?",
                    (just.justification_id,),
                ).fetchone()
                current_home = str(current["home_bank_id"] or "") if current and current["home_bank_id"] else ""
                if current_home and home and current_home != home:
                    raise TmsAuthzError("justification_home_conflict")
                if current_home and not home:
                    home = current_home
                conn.execute(
                    """
                    INSERT INTO tms_justifications(
                      id, conclusion_id, premises_json, kind, valid, reason, actor,
                      policy_version, metadata_json, created_at, updated_at, home_bank_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                      valid=excluded.valid,
                      reason=excluded.reason,
                      updated_at=excluded.updated_at,
                      metadata_json=excluded.metadata_json,
                      home_bank_id=COALESCE(tms_justifications.home_bank_id, excluded.home_bank_id)
                    """,
                    (
                        just.justification_id,
                        just.conclusion_id,
                        json.dumps(list(just.premises), ensure_ascii=False),
                        just.kind,
                        1 if just.valid else 0,
                        just.reason,
                        just.actor,
                        just.policy_version,
                        json.dumps(just.metadata or {}, ensure_ascii=False),
                        now,
                        now,
                        home,
                    ),
                )
                return
            conn.execute(
                """
                INSERT INTO tms_justifications(
                  id, conclusion_id, premises_json, kind, valid, reason, actor,
                  policy_version, metadata_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                  valid=excluded.valid,
                  reason=excluded.reason,
                  updated_at=excluded.updated_at,
                  metadata_json=excluded.metadata_json
                """,
                (
                    just.justification_id,
                    just.conclusion_id,
                    json.dumps(list(just.premises), ensure_ascii=False),
                    just.kind,
                    1 if just.valid else 0,
                    just.reason,
                    just.actor,
                    just.policy_version,
                    json.dumps(just.metadata or {}, ensure_ascii=False),
                    now,
                    now,
                ),
            )

    def persist_belief(self, node_id: str, status: BeliefStatus, reason_codes: list[str] | None = None) -> None:
        now = _now()
        home = self._source_home(node_id)
        with self.db.transaction() as conn:
            columns = {row[1] for row in conn.execute("PRAGMA table_info(tms_beliefs)")}
            if "home_bank_id" in columns:
                current = conn.execute(
                    "SELECT home_bank_id FROM tms_beliefs WHERE node_id=?",
                    (node_id,),
                ).fetchone()
                current_home = str(current["home_bank_id"] or "") if current and current["home_bank_id"] else ""
                if current_home and home and current_home != home:
                    raise TmsAuthzError("belief_home_conflict")
                if current_home and not home:
                    home = current_home
                instance = "tbi_" + node_id.replace(":", "_").replace("/", "_")
                conn.execute(
                    """
                    INSERT INTO tms_beliefs(
                      node_id, status, reason_codes_json, updated_at, home_bank_id, belief_instance_id
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(node_id) DO UPDATE SET
                      status=excluded.status,
                      reason_codes_json=excluded.reason_codes_json,
                      updated_at=excluded.updated_at,
                      home_bank_id=COALESCE(tms_beliefs.home_bank_id, excluded.home_bank_id),
                      belief_instance_id=COALESCE(tms_beliefs.belief_instance_id, excluded.belief_instance_id)
                    """,
                    (
                        node_id,
                        status.value,
                        json.dumps(list(reason_codes or []), ensure_ascii=False),
                        now,
                        home,
                        instance,
                    ),
                )
                return
            conn.execute(
                """
                INSERT INTO tms_beliefs(node_id, status, reason_codes_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(node_id) DO UPDATE SET
                  status=excluded.status,
                  reason_codes_json=excluded.reason_codes_json,
                  updated_at=excluded.updated_at
                """,
                (
                    node_id,
                    status.value,
                    json.dumps(list(reason_codes or []), ensure_ascii=False),
                    now,
                ),
            )

    def add_and_persist(
        self,
        conclusion_id: str,
        premises: list[str],
        *,
        kind: str = "support",
        reason: str = "",
        actor: str = "",
    ) -> dict[str, Any]:
        if kind != "contradict" and sense_now_review_hold(self.db, [conclusion_id, *premises], dependent=True):
            return {"ok": False, "detail": "sense_now_needs_review"}
        snap = self._engine_snapshot()
        persisting = False
        just = self.engine.add_justification(
            conclusion_id,
            premises,
            kind=kind,
            reason=reason,
            actor=actor,
        )
        try:
            for premise in premises:
                truth = observed_premise_truth(self.db, premise)
                if truth is not None:
                    self.engine.set_premise_truth(premise, truth)
            prior = dict(self.engine._belief)
            prop = self.engine.propagate([conclusion_id, *premises])
            if not prop.ok:
                self._restore_engine(snap, drop_ids=(just.justification_id,))
                bel = self.engine.belief(conclusion_id)
                return {
                    "ok": False,
                    "detail": "budget_exceeded",
                    "justification": just.model_dump(mode="json"),
                    "belief": bel.model_dump(mode="json"),
                    "propagate": prop.model_dump(mode="json"),
                }
            homes = node_banks(self.db, conclusion_id)
            home = homes[0] if len(homes) == 1 else None
            self._drop_foreign_beliefs(prior, home)
            prop.changed = [
                ch for ch in prop.changed
                if not outside_home_bank(self.db, ch["node_id"], home)
            ]
            writes: list[tuple[str, BeliefStatus, list[str]]] = [
                (ch["node_id"], BeliefStatus(ch["to"]), ["propagate"])
                for ch in prop.changed
            ]
            bel = self.engine.belief(conclusion_id)
            writes.append((conclusion_id, bel.status, list(bel.reason_codes)))
            persisting = True
            with self.db.transaction():
                if kind != "contradict" and sense_now_review_hold(self.db, [conclusion_id, *premises], dependent=True):
                    self._restore_engine(snap, drop_ids=(just.justification_id,))
                    return {"ok": False, "detail": "sense_now_needs_review"}
                self._commit_together([just], writes)
        except Exception as exc:
            self._restore_engine(snap, drop_ids=(just.justification_id,))
            if persisting:
                raise
            failed = self.engine.belief(conclusion_id)
            return {
                "ok": False,
                "detail": "recompute_failed",
                "error": type(exc).__name__,
                "justification": just.model_dump(mode="json"),
                "belief": failed.model_dump(mode="json"),
            }
        return {
            "ok": prop.ok,
            "justification": just.model_dump(mode="json"),
            "belief": bel.model_dump(mode="json"),
            "propagate": prop.model_dump(mode="json"),
        }

    def propagate_for_access(
        self,
        access: Any,
        seed_ids: list[str],
        *,
        home_bank_id: str,
        authz_revision: str | None = None,
        max_nodes: int | None = None,
        max_depth: int | None = None,
    ) -> dict[str, Any]:
        """Recompute beliefs for one bank. Rejects stale grants before and at commit."""
        seeds = [str(s) for s in seed_ids if str(s).strip()]
        prior = dict(self.engine._belief)
        bound = assert_propagate_allowed(
            self.db,
            access,
            seeds,
            home_bank_id=home_bank_id,
            authz_revision=authz_revision,
        )
        if sense_now_review_hold(self.db, seeds, dependent=True):
            raise TmsAuthzError("sense_now_needs_review", status=409)
        prop = self.engine.propagate(seeds, max_nodes=max_nodes, max_depth=max_depth)
        try:
            with self.db.transaction():
                assert_propagate_allowed(
                    self.db,
                    access,
                    seeds,
                    home_bank_id=home_bank_id,
                    authz_revision=bound,
                )
                if sense_now_review_hold(self.db, seeds + [ch["node_id"] for ch in prop.changed], dependent=True):
                    raise TmsAuthzError("sense_now_needs_review", status=409)
                if not prop.ok:
                    raise TmsAuthzError("budget_exceeded", status=409)
        except Exception:
            self.engine._belief.clear()
            self.engine._belief.update(prior)
            raise
        self._drop_foreign_beliefs(prior, home_bank_id)
        return {
            "ok": True,
            "authz_revision": bound,
            "home_bank_id": home_bank_id,
            "result": prop.model_dump(mode="json"),
        }

    def projected_for_access(self, node_id: str, access: Any) -> Belief:
        blocked = read_blocked(self.db, access)
        if blocked:
            return Belief(
                node_id=node_id,
                status=BeliefStatus.UNKNOWN,
                reason_codes=[blocked],
            )
        if getattr(access, "is_node_admin", False):
            return self._withhold_stale_verified_fact(node_id, self.get_belief(node_id))
        banks = {str(b) for b in (getattr(access, "banks", None) or [])}
        owner = node_banks(self.db, node_id)
        if len(owner) != 1 or owner[0] not in banks:
            # Unknown ownership (including Knowledge nodes) is not personal,
            # and a foreign bank is not a refutation.
            reason = "not_authorized" if owner and owner[0] not in banks else "ownership_unresolved"
            return Belief(
                node_id=node_id,
                status=BeliefStatus.UNKNOWN,
                supporting_justification_ids=[],
                reason_codes=["unknown", reason],
            )
        if sense_now_review_hold(self.db, [node_id], dependent=True):
            return Belief(node_id=node_id, status=BeliefStatus.UNKNOWN, reason_codes=["needs_review"])
        visible: set[str] = set()
        for jid in self.engine._by_conclusion.get(node_id, []):
            for premise in self.engine._justifications[jid].premises:
                premise_owner = node_banks(self.db, premise)
                if len(premise_owner) == 1 and premise_owner[0] in banks:
                    visible.add(premise)
        return self._withhold_stale_verified_fact(
            node_id,
            self.engine.projected_belief(node_id, visible),
        )

    def get_belief(self, node_id: str) -> Belief:
        """Prefer persisted belief (cross-instance), else in-memory engine."""
        if sense_now_review_hold(self.db, [node_id], dependent=True):
            return Belief(node_id=node_id, status=BeliefStatus.UNKNOWN, reason_codes=["needs_review"])
        with self.db.exclusive() as conn:
            row = conn.execute(
                "SELECT status, reason_codes_json FROM tms_beliefs WHERE node_id=?",
                (node_id,),
            ).fetchone()
        if row:
            try:
                codes = json.loads(row["reason_codes_json"] or "[]")
            except json.JSONDecodeError:
                codes = []
            return Belief(
                node_id=node_id,
                status=BeliefStatus(str(row["status"])),
                reason_codes=list(codes) if isinstance(codes, list) else [],
            )
        return self.engine.belief(node_id)

    def invalidate_node(
        self,
        node_id: str,
        *,
        reason: str = "invalidated",
        actor: str = "",
    ) -> dict[str, Any]:
        snap = self._engine_snapshot()
        persisting = False
        retracted: list[Justification] = []
        try:
            self.engine.set_premise_truth(node_id, "false")
            for jid in list(self.engine._by_conclusion.get(node_id, [])):
                if self.engine.retract_justification(jid):
                    retracted.append(self.engine._justifications[jid])
            prop = self.engine.propagate([node_id])
            if not prop.ok:
                self._restore_engine(snap)
                shown = self._withhold_stale_verified_fact(node_id, self.engine.belief(node_id))
                return {
                    "ok": False,
                    "detail": "budget_exceeded",
                    "node_id": node_id,
                    "belief": shown.model_dump(mode="json"),
                    "propagate": prop.model_dump(mode="json"),
                }
            self.engine._belief[node_id] = BeliefStatus.OUT
            writes: list[tuple[str, BeliefStatus, list[str]]] = []
            for ch in prop.changed:
                if ch["node_id"] == node_id:
                    continue
                writes.append((ch["node_id"], BeliefStatus(ch["to"]), ["invalidate", reason]))
            writes.append((node_id, BeliefStatus.OUT, [reason, actor or "system"]))
            persisting = True
            self._commit_together(retracted, writes)
        except Exception as exc:
            self._restore_engine(snap)
            if persisting:
                raise
            shown = self._withhold_stale_verified_fact(node_id, self.engine.belief(node_id))
            return {
                "ok": False,
                "detail": "recompute_failed",
                "error": type(exc).__name__,
                "node_id": node_id,
                "belief": shown.model_dump(mode="json"),
            }
        return {
            "ok": True,
            "node_id": node_id,
            "belief": self.get_belief(node_id).model_dump(mode="json"),
            "propagate": prop.model_dump(mode="json"),
        }
