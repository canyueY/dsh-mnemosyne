# -*- coding: utf-8 -*-
"""Compare local state, the signed history, the pin, and one external copy.

Agreement of every copy the attacker can rewrite is not proof of the latest state.
"""
from __future__ import annotations

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.trust_authority_protocol import AuthorityLog


class TrustClient:
    production_boundary = False

    def __init__(self, public: Ed25519PublicKey) -> None:
        self.public = public

    def assess(self, *, history: bytes | None, external: bytes | None, pin: dict | None, local_digest: str, online: bool) -> dict:
        base = {"production_boundary": False, "high_risk_allowed": False, "latest_proven": False}
        if not online or history is None or external is None or pin is None:
            return {**base, "status": "RECOVERY_REQUIRED", "reason": "publisher_unavailable" if history is None or external is None else "offline_pin_not_authorization"}
        try:
            signed = AuthorityLog.verify_history(history, self.public)
            published = AuthorityLog.verify_history(external, self.public)
        except IsolatedMigrationError as exc:
            return {**base, "status": "RECOVERY_REQUIRED", "reason": str(exc)}
        head = signed["head"]
        external_head = published["head"]
        if head["authority_id"] != pin["authority_id"] or external_head["authority_id"] != pin["authority_id"]:
            return {**base, "status": "RECOVERY_REQUIRED", "reason": "authority_replaced"}
        if local_digest != head["registry_digest"]:
            return {**base, "status": "RECOVERY_REQUIRED", "reason": "local_registry_rolled_back"}
        if int(head["authority_revision"]) < int(pin["last_accepted_revision"]):
            return {**base, "status": "RECOVERY_REQUIRED", "reason": "history_behind_pin"}
        if int(pin["last_accepted_revision"]) < int(external_head["authority_revision"]):
            return {**base, "status": "RECOVERY_REQUIRED", "reason": "pin_behind_external"}
        if head["state_digest"] != external_head["state_digest"]:
            return {**base, "status": "RECOVERY_REQUIRED", "reason": "external_disagrees"}
        if not set(pin["revocations"]).issubset(set(head["revocations"])):
            return {**base, "status": "RECOVERY_REQUIRED", "reason": "revocation_shrunk"}
        agreed = head["state_digest"] == pin["last_accepted_state_digest"] == external_head["state_digest"]
        return {
            **base,
            "status": "matched" if agreed else "RECOVERY_REQUIRED",
            "reason": "copies_agree" if agreed else "pin_not_current",
            "high_risk_allowed": agreed,
            "latest_proven": False,
        }
