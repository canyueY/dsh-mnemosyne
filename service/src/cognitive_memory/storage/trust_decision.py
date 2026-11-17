# -*- coding: utf-8 -*-
"""Local verification and freshness are separate. Checked-at is not a freshness proof."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

LOCAL_VERIFIED = "LOCAL_VERIFIED"
FRESHNESS_REQUIRED = "FRESHNESS_REQUIRED"
HIGH_ASSURANCE = "HIGH_ASSURANCE"
_RANK = {LOCAL_VERIFIED: 1, FRESHNESS_REQUIRED: 2, HIGH_ASSURANCE: 3}


@dataclass
class TrustDecision:
    status: str
    authority_id: str = ""
    domain: str = ""
    revision: int = 0
    generation: int = 0
    signature_valid: bool = False
    history_consistent: bool = False
    local_copies_consistent: bool = False
    freshness_proven: bool = False
    freshness_source: str = "none"
    resists_local_admin: bool = False
    reason_codes: list[str] = field(default_factory=list)
    checked_at: str = ""
    allowed: bool = False

    def as_dict(self) -> dict:
        return {
            "status": self.status,
            "authority_id": self.authority_id,
            "domain": self.domain,
            "revision": self.revision,
            "generation": self.generation,
            "signature_valid": self.signature_valid,
            "history_consistent": self.history_consistent,
            "local_copies_consistent": self.local_copies_consistent,
            "freshness_proven": self.freshness_proven,
            "freshness_source": self.freshness_source,
            "resists_local_admin": self.resists_local_admin,
            "reason_codes": list(self.reason_codes),
            "checked_at": self.checked_at,
            "allowed": self.allowed,
        }


def now_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def apply_policy(decision: TrustDecision, policy: str) -> TrustDecision:
    """A lower requested policy cannot replace a higher fixed requirement."""
    if policy not in _RANK:
        decision.allowed = False
        decision.reason_codes.append("policy_unknown")
        return decision
    if policy == LOCAL_VERIFIED:
        decision.allowed = decision.status == "TRUSTED" and decision.signature_valid and decision.history_consistent and decision.local_copies_consistent
        return decision
    if policy == FRESHNESS_REQUIRED:
        proven = (
            decision.status == "TRUSTED"
            and decision.signature_valid
            and decision.history_consistent
            and decision.local_copies_consistent
            and decision.freshness_proven
            and decision.freshness_source not in {"", "none", "local_pin"}
        )
        decision.allowed = proven
        if not proven:
            decision.reason_codes.append("freshness_not_proven")
        return decision
    decision.allowed = False
    decision.resists_local_admin = False
    decision.reason_codes.append("admin_boundary_not_met")
    return decision


def downgrade_rejected(required: str, requested: str) -> bool:
    return requested in _RANK and required in _RANK and _RANK[requested] < _RANK[required]
