# -*- coding: utf-8 -*-
"""Publish a checkpoint the authority already signed.

The publisher does not sign, does not rewrite history, and does not treat a
timeout as success. A signature that verifies is not by itself the latest state.
"""
from __future__ import annotations

import threading
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from cognitive_memory.storage.audit_ledger import AuditLedger
from cognitive_memory.storage.checkpoint_store import CheckpointStore
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.trust_authority_protocol import (
    GENESIS,
    PROTOCOL,
    AuthorityLog,
    canonical,
    fingerprint,
)


class CheckpointPublisher:
    def __init__(self, directory: Path, public: Ed25519PublicKey, trust_domain_id: str) -> None:
        self.public = public
        self.authority_id = fingerprint(public)
        self.trust_domain_id = trust_domain_id
        self.store = CheckpointStore(directory)
        self.audit = AuditLedger(directory / "audit.jsonl")
        self._requests: dict[str, str] = {}
        self._lock = threading.Lock()
        self.reachable = True
        self.lose_response = False
        self.writer_id = "publisher"
        self._claim_writer()

    def _claim_writer(self) -> None:
        lock = self.store.directory / "writer"
        if lock.is_file() and lock.read_text(encoding="utf-8") != self.writer_id:
            raise IsolatedMigrationError("dual_writer", committed=False)
        lock.write_text(self.writer_id, encoding="utf-8")

    def release(self) -> None:
        lock = self.store.directory / "writer"
        if lock.is_file():
            lock.unlink()

    def submit(self, entry: dict, request_id: str) -> dict:
        if not self.reachable:
            self.audit.add("rejected", {"request_id": request_id, "reason": "publisher_unavailable"})
            return {"status": "rejected", "reason": "publisher_unavailable", "committed": False}
        try:
            with self._lock:
                return self._submit_locked(entry, request_id)
        except IsolatedMigrationError as exc:
            reason = str(exc)
            status = "commit_unknown" if reason == "publication_commit_unknown" else "rejected"
            if reason == "history_forked":
                status = "forked"
            self.audit.add(status, {"request_id": request_id, "reason": reason})
            return {"status": status, "reason": reason, "committed": reason == "publication_commit_unknown"}

    def _submit_locked(self, entry: dict, request_id: str) -> dict:
        digest = self._verified_digest(entry)
        if request_id in self._requests and self._requests[request_id] != digest:
            raise IsolatedMigrationError("publication_conflict", committed=False)
        if self._known(digest) and self.store.head()["state_digest"] != digest:
            raise IsolatedMigrationError("stale_checkpoint", committed=False)
        if request_id in self._requests or (self._known(digest) and self.store.head()["state_digest"] == digest):
            self._requests[request_id] = digest
            return {"status": "accepted", "reason": "idempotent", "committed": True, "state_digest": digest}
        head = self.store.head()
        previous = entry["checkpoint"]["previous_state_digest"]
        if head is None:
            if previous != GENESIS:
                raise IsolatedMigrationError("authority_rejected", committed=False)
        elif previous == head["state_digest"]:
            self._monotonic(head, entry["checkpoint"])
        elif self._known(previous):
            self.store.remember_fork(entry)
            raise IsolatedMigrationError("history_forked", committed=False)
        else:
            raise IsolatedMigrationError("authority_rejected", committed=False)
        self.store.append(entry)
        self._requests[request_id] = digest
        self.audit.add("accepted", {"request_id": request_id, "state_digest": digest})
        if self.lose_response:
            raise IsolatedMigrationError("publication_commit_unknown", committed=True)
        return {"status": "accepted", "reason": "published", "committed": True, "state_digest": digest}

    def _verified_digest(self, entry: dict) -> str:
        checkpoint = entry["checkpoint"]
        if checkpoint.get("protocol") != PROTOCOL or checkpoint.get("trust_domain_id") != self.trust_domain_id:
            raise IsolatedMigrationError("authority_rejected", committed=False)
        if checkpoint.get("authority_id") != self.authority_id or checkpoint.get("key_id") != self.authority_id:
            raise IsolatedMigrationError("authority_replaced", committed=False)
        if "hostname" in checkpoint or "server" in checkpoint:
            raise IsolatedMigrationError("authority_rejected", committed=False)
        prefix = self._prefix(checkpoint["previous_state_digest"])
        if prefix is None:
            raise IsolatedMigrationError("authority_rejected", committed=False)
        payload = {
            "protocol": PROTOCOL,
            "authority_id": self.authority_id,
            "trust_domain_id": self.trust_domain_id,
            "entries": prefix + [entry],
        }
        AuthorityLog.verify_history(canonical(payload), self.public)
        return checkpoint["state_digest"]

    def _prefix(self, previous: str) -> list[dict] | None:
        if previous == GENESIS:
            return []
        rows: list[dict] = []
        for item in self.store.entries():
            rows.append(item)
            if item["checkpoint"]["state_digest"] == previous:
                return rows
        return None

    def _known(self, digest: str) -> bool:
        return any(item["checkpoint"]["state_digest"] == digest for item in self.store.entries())

    def _monotonic(self, head: dict, checkpoint: dict) -> None:
        if int(checkpoint["authority_revision"]) <= int(head["authority_revision"]):
            raise IsolatedMigrationError("authority_rejected", committed=False)
        if int(checkpoint["generation"]) < int(head["generation"]):
            raise IsolatedMigrationError("authority_rejected", committed=False)
        if not set(head["revocations"]).issubset(set(checkpoint["revocations"])):
            raise IsolatedMigrationError("revocation_shrunk", committed=False)
