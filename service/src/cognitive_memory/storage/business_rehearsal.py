# -*- coding: utf-8 -*-
"""Test adapters. They ask the Trust Client and do not judge cognitive facts."""
from __future__ import annotations

from cognitive_memory.storage.trust_client_api import EXPIRED, REVOKED, TRUSTED, UNTRUSTED
from cognitive_memory.storage.trust_decision import FRESHNESS_REQUIRED, HIGH_ASSURANCE, LOCAL_VERIFIED, TrustDecision


class ServiceAdapter:
    """A rehearsal stand-in for Core, CBCC, TMS, or the agent runtime."""

    def __init__(self, host, name: str, *, policy: str = LOCAL_VERIFIED) -> None:
        self.name = name
        self.policy = policy
        self.client = host.client
        self._cache: dict[str, str] = {}

    def cached_identity(self, subject: str) -> str:
        """Return a cached answer only while it still matches the client."""
        current = self.client.verify_node(subject)
        cached = self._cache.get(subject)
        if cached is not None and cached != current:
            self._cache.pop(subject, None)
            return current
        if cached is None:
            self._cache[subject] = current
        return current

    def remember(self, subject: str, status: str) -> None:
        self._cache[subject] = status

    def authorize(self, kind: str, subject: str, *, expires_at: str | None = None, now: str | None = None, requested: str | None = None) -> TrustDecision:
        if kind == "grant":
            status = self.client.verify_grant(subject, expires_at=expires_at, now=now)
        elif kind == "delegation":
            status = self.client.verify_delegation(subject)
        elif kind == "identity":
            status = self.cached_identity(subject)
        else:
            status = self.client.get_trust_status()
        operation = "status"
        if self.policy == FRESHNESS_REQUIRED:
            operation = "high_risk"
        elif self.policy == HIGH_ASSURANCE:
            operation = "high_assurance"
        decision = self.client.decide(operation, requested=requested or self.policy)
        if status in {REVOKED, EXPIRED, UNTRUSTED} or status != TRUSTED:
            decision.allowed = False
            if status not in decision.reason_codes:
                decision.reason_codes.append(status)
        return decision
