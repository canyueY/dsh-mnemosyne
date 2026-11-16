# -*- coding: utf-8 -*-
"""The only trust answers business code should ask for."""
from __future__ import annotations

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError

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

    def verify_grant(self, principal_id: str) -> str:
        if self.get_trust_status() != TRUSTED:
            return self.get_trust_status()
        return self._revoked(principal_id)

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
        return self.get_trust_status()

    def require_trust(self) -> None:
        status = self.get_trust_status()
        if status != TRUSTED:
            raise IsolatedMigrationError(status, committed=False)

    def _revoked(self, subject_id: str) -> str:
        status = self.get_trust_status()
        if status != TRUSTED:
            return status
        if subject_id in self.host.revoked_ids():
            return REVOKED
        return TRUSTED
