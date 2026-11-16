# -*- coding: utf-8 -*-
"""Isolated prototype of an external monotonic witness.

A file next to the registry is not this control. The same privileged user can
restore that file together with the registry. This module is not imported by
the 037 executor. If the witness cannot be reached, high-risk operations stop.
"""
from __future__ import annotations

import json
from pathlib import Path

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.registry_durability import assess
from cognitive_memory.storage.trust_registry import load_registry


def _reject_rewind(current_generation: int, current_revoked: set[str], generation: int, revoked: set[str]) -> None:
    if generation < current_generation or not current_revoked.issubset(revoked):
        raise IsolatedMigrationError("witness_rollback_rejected", committed=False)


class MemoryWitness:
    """Stand-in for a witness the local restore path cannot write."""

    def __init__(self) -> None:
        self.generation = 0
        self.revoked: set[str] = set()
        self.reachable = True

    def commit(self, generation: int, revoked: set[str]) -> None:
        if not self.reachable:
            raise IsolatedMigrationError("witness_unavailable", committed=False)
        _reject_rewind(self.generation, self.revoked, generation, revoked)
        self.generation = int(generation)
        self.revoked = set(revoked)

    def head(self) -> tuple[int, set[str]]:
        if not self.reachable:
            raise IsolatedMigrationError("witness_unavailable", committed=False)
        return self.generation, set(self.revoked)


class LocalFileWitness:
    """Negative control. Restoring this file defeats the check."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.reachable = True

    def _read(self) -> tuple[int, set[str]]:
        if not self.path.is_file():
            return 0, set()
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        return int(payload["generation"]), set(payload["revoked"])

    def commit(self, generation: int, revoked: set[str]) -> None:
        if not self.reachable:
            raise IsolatedMigrationError("witness_unavailable", committed=False)
        current_generation, current_revoked = self._read()
        _reject_rewind(current_generation, current_revoked, generation, revoked)
        self.path.write_text(
            json.dumps({"generation": int(generation), "revoked": sorted(revoked)}, sort_keys=True),
            encoding="utf-8",
        )

    def head(self) -> tuple[int, set[str]]:
        if not self.reachable:
            raise IsolatedMigrationError("witness_unavailable", committed=False)
        return self._read()


def judge(registry: Path, witness: MemoryWitness | LocalFileWitness) -> dict:
    try:
        generation, revoked = witness.head()
    except IsolatedMigrationError as exc:
        if str(exc) != "witness_unavailable":
            raise
        return {"status": "RECONCILE_REQUIRED", "reason": "witness_unavailable", "high_risk_allowed": False}
    try:
        document = load_registry(registry)
        state = assess(registry)
    except IsolatedMigrationError as exc:
        return {"status": "RECONCILE_REQUIRED", "reason": str(exc), "high_risk_allowed": False}
    active = {item["fingerprint"] for item in document["anchors"] if item.get("lifecycle") == "ACTIVE"}
    local_generation = int(state["generation"] or 0)
    if state["status"] != "trusted" or local_generation < generation or active & revoked:
        return {"status": "RECONCILE_REQUIRED", "reason": "witness_disagrees", "high_risk_allowed": False}
    return {"status": "trusted", "reason": "witness_agrees", "high_risk_allowed": True}


def require_high_risk(judgment: dict) -> None:
    if not judgment.get("high_risk_allowed"):
        raise IsolatedMigrationError("RECONCILE_REQUIRED", committed=False)
