# -*- coding: utf-8 -*-
"""Single-host trust runtime. Local agreement is not an admin-proof latest state."""
from __future__ import annotations

import json
from pathlib import Path

from cognitive_memory.storage.audit_manager import AuditManager
from cognitive_memory.storage.authority_ledger import AuthorityLedger
from cognitive_memory.storage.checkpoint_publisher import CheckpointPublisher
from cognitive_memory.storage.client_pin import PinStore
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.key_manager import KeyManager
from cognitive_memory.storage.trust_authority_protocol import AuthorityLog, checkpoint_body
from cognitive_memory.storage.trust_client_api import (
    FORKED,
    RECOVERY_REQUIRED,
    STALE,
    TRUSTED,
    TrustClient,
    UNKNOWN,
)

DOMAIN = "personal-domain"
_OUT_OF_SCOPE = "local_admin_restored_every_copy"


class SingleHost:
    resists_local_admin = False

    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.keys = KeyManager(self.root / "keys")
        self.pin = PinStore(self.root / "pin.json")
        self.audit = AuditManager(self.root / "audit.jsonl")
        self.ledger: AuthorityLedger | None = None
        self.publisher: CheckpointPublisher | None = None
        self.status_name = UNKNOWN
        self.client = TrustClient(self)
        self._closed = False

    def initialize(self) -> str:
        if (self.root / "ledger.json").exists():
            raise IsolatedMigrationError("authority_exists", committed=False)
        self.root.mkdir(parents=True, exist_ok=True)
        authority_id = self.keys.create("authority")
        self.keys.create("custody")
        self.keys.create("operational")
        key = self.keys.load("authority")
        if self.keys.public_record("custody")["fingerprint"] == authority_id:
            raise IsolatedMigrationError("key_role_rejected", committed=False)
        log = AuthorityLog(DOMAIN, key)
        log.append(self._body(log, revocations=[]))
        self.ledger = AuthorityLedger(self.root / "ledger.json", log)
        self.ledger.save()
        self.publisher = CheckpointPublisher(self.root / "publisher", key.public_key(), DOMAIN)
        published = self.publisher.submit(log.entries[-1], "init")
        if published["status"] != "accepted":
            self.status_name = RECOVERY_REQUIRED
            return self.status_name
        self.pin.bind_first(key.public_key(), log.export_history(), verified_at="2026-11-16T00:00:00Z")
        self.audit.record(actor="owner-1", action="initialize", before={}, after={"authority_id": authority_id}, key_id=authority_id, result=TRUSTED, reason="initialized")
        self.status_name = TRUSTED
        self._closed = False
        return self.status_name

    def start(self) -> str:
        try:
            key = self.keys.load("authority")
            self.ledger = AuthorityLedger.load(self.root / "ledger.json", key, DOMAIN)
            self.publisher = CheckpointPublisher(self.root / "publisher", key.public_key(), DOMAIN)
            self._republish_ledger_head(key)
            verified = self.publisher.store.verify(key.public_key())
            pin = self.pin.read()
            head = self.ledger.head()
            if pin is None or verified["head"] is None:
                self.status_name = RECOVERY_REQUIRED
                return self.status_name
            if pin["authority_id"] != head["authority_id"]:
                self.status_name = RECOVERY_REQUIRED
                return self.status_name
            if int(head["authority_revision"]) < int(pin["last_accepted_revision"]):
                self.status_name = STALE
                return self.status_name
            if head["state_digest"] != verified["head"]["state_digest"]:
                self.status_name = RECOVERY_REQUIRED
                return self.status_name
            if self.publisher.store.forks():
                self.status_name = FORKED
                return self.status_name
            if head["state_digest"] != pin["last_accepted_state_digest"]:
                self.pin.observe(key.public_key(), self.ledger.log.export_history(), verified_at=pin["last_verified_at"], online=True)
            self.status_name = TRUSTED
        except (IsolatedMigrationError, json.JSONDecodeError, OSError):
            self.status_name = RECOVERY_REQUIRED
        self._closed = False
        return self.status_name

    def revoke_node(self, node_id: str, *, actor: str = "owner-1", crash: str | None = None) -> str:
        if self.status_name != TRUSTED or self.ledger is None:
            return self.status_name
        before = {"revision": self.ledger.head()["authority_revision"], "revocations": list(self.ledger.head()["revocations"])}
        key = self.keys.load("authority")
        if self.audit.fail and crash is None:
            self.audit.record(actor=actor, action="revoke", before=before, after=before, key_id=fingerprint_of(key), result="audit_failed", reason="audit_failed")
        revocations = list(before["revocations"]) + [node_id]
        self.ledger.log.append(self._body(self.ledger.log, revocations=revocations))
        try:
            self.ledger.save(crash=crash)
        except IsolatedMigrationError as exc:
            if not exc.committed:
                try:
                    self.ledger = AuthorityLedger.load(self.root / "ledger.json", key, DOMAIN)
                    self.status_name = TRUSTED
                except IsolatedMigrationError:
                    self.status_name = RECOVERY_REQUIRED
                return self.status_name
            self.status_name = RECOVERY_REQUIRED
            return self.status_name
        published = self.publisher.submit(self.ledger.log.entries[-1], f"revoke-{node_id}-{before['revision']}")
        if published["status"] == "forked":
            self.status_name = FORKED
            return self.status_name
        if published["status"] != "accepted":
            self.status_name = RECOVERY_REQUIRED
            return self.status_name
        self.pin.observe(key.public_key(), self.ledger.log.export_history(), verified_at="2026-11-16T00:01:00Z", online=True)
        self.audit.record(
            actor=actor, action="revoke", before=before,
            after={"revision": self.ledger.head()["authority_revision"], "revocations": revocations},
            key_id=fingerprint_of(key), result=TRUSTED, reason="revoked",
        )
        self.status_name = TRUSTED
        return self.status_name

    def rotate_authority(self, *, crash: str | None = None) -> str:
        if self.ledger is None:
            return RECOVERY_REQUIRED
        old = self.keys.public_record("authority")["fingerprint"]
        self.keys.revoke("authority")
        if crash == "during_rotation":
            self.status_name = RECOVERY_REQUIRED
            return self.status_name
        new_id = self.keys.create("authority")
        record = {"previous": old, "successor": new_id, "purpose": "development"}
        (self.root / "rotation.json").write_text(json.dumps(record, sort_keys=True), encoding="utf-8")
        self.status_name = RECOVERY_REQUIRED
        self.audit.record(actor="owner-1", action="rotate", before={"authority_id": old}, after=record, key_id=new_id, result=RECOVERY_REQUIRED, reason="rotation_requires_new_history")
        return self.status_name

    def shutdown(self) -> str:
        if self.status_name != TRUSTED:
            (self.root / "closed.json").write_text(self.status_name, encoding="utf-8")
            self._closed = True
            return self.status_name
        (self.root / "closed.json").write_text(TRUSTED, encoding="utf-8")
        self._closed = True
        return TRUSTED

    def _republish_ledger_head(self, key) -> None:
        if self.publisher is None or self.ledger is None:
            return
        try:
            verified = self.publisher.store.verify(key.public_key())
        except IsolatedMigrationError:
            return
        head = self.ledger.head()
        if verified["head"] is not None and verified["head"]["state_digest"] == head["state_digest"]:
            return
        self.publisher.submit(self.ledger.log.entries[-1], f"reconcile-{head['state_digest'][:12]}")

    def revoked_ids(self) -> set[str]:
        if self.ledger is None or self.ledger.log.head() is None:
            return set()
        return set(self.ledger.head()["revocations"])

    def pin_behind_history(self) -> bool:
        pin = self.pin.read()
        if pin is None or self.ledger is None:
            return False
        return int(pin["last_accepted_revision"]) < int(self.ledger.head()["authority_revision"])

    def _body(self, log: AuthorityLog, *, revocations: list[str]) -> dict:
        previous = log.head()["state_digest"] if log.head() else "0" * 64
        revision = 1 if log.head() is None else int(log.head()["authority_revision"]) + 1
        return checkpoint_body(
            trust_domain_id=DOMAIN,
            authority_id=log.authority_id,
            authority_revision=revision,
            generation=revision,
            registry_digest=f"{revision:064d}"[-64:],
            revocations=revocations,
            previous_state_digest=previous,
            issued_at="2026-11-16T00:00:00Z",
            expires_at="2027-11-16T00:00:00Z",
            key_id=log.authority_id,
            node_id="node-local",
            principal_id="owner-1",
        )


def fingerprint_of(key) -> str:
    from cognitive_memory.storage.trust_authority_protocol import fingerprint
    return fingerprint(key)
