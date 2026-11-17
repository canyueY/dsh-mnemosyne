# -*- coding: utf-8 -*-
"""The only trust answers business code should ask for."""
from __future__ import annotations

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.trust_decision import (
    FRESHNESS_REQUIRED,
    HIGH_ASSURANCE,
    LOCAL_VERIFIED,
    TrustDecision,
    apply_policy,
    downgrade_rejected,
    now_stamp,
)

TRUSTED = "TRUSTED"
UNTRUSTED = "UNTRUSTED"
REVOKED = "REVOKED"
EXPIRED = "EXPIRED"
UNKNOWN = "UNKNOWN"
STALE = "STALE"
FORKED = "FORKED"
RECOVERY_REQUIRED = "RECOVERY_REQUIRED"


class TrustClient:
    """TRUSTED means the local ledger and pin agree. It does not resist a local admin."""

    resists_local_admin = False

    def __init__(self, host) -> None:
        self.host = host

    def get_trust_status(self) -> str:
        return self.host.status_name

    def verify_authority(self) -> str:
        return self.get_trust_status()

    def verify_checkpoint(self) -> str:
        return self.get_trust_status()

    def verify_principal(self, principal_id: str) -> str:
        return self._revoked(principal_id)

    def verify_node(self, node_id: str) -> str:
        return self._revoked(node_id)

    def verify_revocation(self, subject_id: str) -> str:
        if self.get_trust_status() not in {TRUSTED, REVOKED}:
            return self.get_trust_status()
        if subject_id in self.host.revoked_ids():
            return REVOKED
        return TRUSTED

    def verify_delegation(self, scope: str) -> str:
        if scope == "trust_authority_admin":
            return UNTRUSTED
        if self.get_trust_status() != TRUSTED:
            return self.get_trust_status()
        return TRUSTED

    def verify_freshness(self) -> str:
        if self.host.pin_behind_history():
            return STALE
        if self.decision().freshness_proven:
            return TRUSTED
        return "NOT_PROVEN"

    def require_trust(self, *, policy: str = LOCAL_VERIFIED) -> None:
        decision = self.decide("status" if policy == LOCAL_VERIFIED else "high_risk", requested=policy)
        if not decision.allowed:
            raise IsolatedMigrationError(decision.status if decision.status != TRUSTED else "freshness_not_proven", committed=False)

    def decide(self, operation: str = "status", *, requested: str | None = None) -> TrustDecision:
        if operation == "high_assurance":
            required = HIGH_ASSURANCE
        elif operation == "high_risk":
            required = FRESHNESS_REQUIRED
        else:
            required = LOCAL_VERIFIED
        decision = self.decision()
        if requested is not None and downgrade_rejected(required, requested):
            decision.allowed = False
            decision.reason_codes.append("policy_downgrade_rejected")
            return decision
        return apply_policy(decision, required if requested is None else requested)

    def decision(self) -> TrustDecision:
        head = {}
        if self.host.ledger is not None and self.host.ledger.log.head() is not None:
            head = self.host.ledger.head()
        consistent = self.host.status_name == TRUSTED
        return TrustDecision(
            status=self.host.status_name,
            authority_id=str(head.get("authority_id", "")),
            domain=str(head.get("trust_domain_id", "")),
            revision=int(head.get("authority_revision", 0) or 0),
            generation=int(head.get("generation", 0) or 0),
            signature_valid=consistent,
            history_consistent=consistent,
            local_copies_consistent=consistent,
            freshness_proven=False,
            freshness_source="none",
            resists_local_admin=False,
            reason_codes=[] if consistent else [self.host.status_name],
            checked_at=now_stamp(),
            allowed=False,
        )

    def verify_grant(self, principal_id: str, *, expires_at: str | None = None, now: str | None = None) -> str:
        if expires_at is not None and now is not None and expires_at <= now:
            return EXPIRED
        if self.get_trust_status() != TRUSTED:
            return self.get_trust_status()
        return self._revoked(principal_id)

    def _revoked(self, subject_id: str) -> str:
        status = self.get_trust_status()
        if status != TRUSTED:
            return status
        if subject_id in self.host.revoked_ids():
            return REVOKED
        return TRUSTED
