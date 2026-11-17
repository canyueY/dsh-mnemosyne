# -*- coding: utf-8 -*-
"""Single-host trust runtime. Local agreement is not an admin-proof latest state."""
from __future__ import annotations

import json
import os
from pathlib import Path

from cognitive_memory.storage.audit_manager import AuditManager
from cognitive_memory.storage.authority_ledger import AuthorityLedger
from cognitive_memory.storage.checkpoint_publisher import CheckpointPublisher
from cognitive_memory.storage.checkpoint_store import CheckpointStore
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
        self.commit_phase = "PREPARED"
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

    def start(self, *, crash: str | None = None) -> str:
        try:
            key = self.keys.load("authority")
            self.ledger = AuthorityLedger.load(self.root / "ledger.json", key, DOMAIN)
            self.publisher = CheckpointPublisher(self.root / "publisher", key.public_key(), DOMAIN)
            relation = self._republish_ledger_head(key)
            if relation == "damaged":
                self.status_name = RECOVERY_REQUIRED
                self._closed = False
                return self.status_name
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
            if relation == "diverged" or head["state_digest"] != verified["head"]["state_digest"]:
                self.status_name = FORKED if self.publisher.store.forks() else RECOVERY_REQUIRED
                self._closed = False
                return self.status_name
            if self.publisher.store.forks():
                self.status_name = FORKED
                return self.status_name
            if head["state_digest"] != pin["last_accepted_state_digest"]:
                if crash == "during_pin_advance":
                    os._exit(74)
                self.pin.observe(key.public_key(), self.ledger.log.export_history(), verified_at=pin["last_verified_at"], online=True)
            self._release_lock()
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
        self._acquire_lock()
        self._phase("PREPARED", {"node_id": node_id, "revision": before["revision"]})
        if crash == "exit_before":
            os._exit(71)
        if self.audit.fail and crash is None:
            self._release_lock()
            self.audit.record(actor=actor, action="revoke", before=before, after=before, key_id=fingerprint_of(key), result="audit_failed", reason="audit_failed")
        revocations = list(before["revocations"]) + [node_id]
        self.ledger.log.append(self._body(self.ledger.log, revocations=revocations))
        self._phase("COMMITTING", {"node_id": node_id, "revision": before["revision"]})
        if crash == "exit_during":
            self.ledger.path.with_suffix(".tmp").write_bytes(b"{")
            os._exit(72)
        try:
            self.ledger.save(crash=crash)
        except IsolatedMigrationError as exc:
            if not exc.committed:
                try:
                    self.ledger = AuthorityLedger.load(self.root / "ledger.json", key, DOMAIN)
                    self.status_name = TRUSTED
                except IsolatedMigrationError:
                    self.status_name = RECOVERY_REQUIRED
                self._release_lock()
                return self.status_name
            self._phase("COMMITTED", {"node_id": node_id, "revision": before["revision"] + 1, "pin": "pending"})
            self.status_name = RECOVERY_REQUIRED
            return self.status_name
        self._phase("COMMITTED", {"node_id": node_id, "revision": self.ledger.head()["authority_revision"], "pin": "pending"})
        if crash == "exit_after":
            os._exit(73)
        published = self.publisher.submit(self.ledger.log.entries[-1], f"revoke-{node_id}-{before['revision']}")
        if published["status"] == "forked":
            self.status_name = FORKED
            self._release_lock()
            return self.status_name
        if published["status"] == "commit_unknown":
            self._phase("COMMIT_UNKNOWN", {"node_id": node_id})
            self.status_name = RECOVERY_REQUIRED
            return self.status_name
        if published["status"] != "accepted":
            self.status_name = RECOVERY_REQUIRED
            self._release_lock()
            return self.status_name
        self.pin.observe(key.public_key(), self.ledger.log.export_history(), verified_at="2026-11-16T00:01:00Z", online=True)
        self.audit.record(
            actor=actor, action="revoke", before=before,
            after={"revision": self.ledger.head()["authority_revision"], "revocations": revocations},
            key_id=fingerprint_of(key), result=TRUSTED, reason="revoked",
        )
        self._release_lock()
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

    def _republish_ledger_head(self, key) -> str:
        """Catch up a verified shorter publisher. An unreadable file is left unchanged."""
        if self.publisher is None or self.ledger is None:
            return "damaged"
        try:
            verified = self.publisher.store.verify(key.public_key())
        except (IsolatedMigrationError, json.JSONDecodeError, UnicodeError, OSError):
            return "damaged"
        if verified["head"] is None:
            return "damaged"
        ledger_digests = [item["checkpoint"]["state_digest"] for item in self.ledger.log.entries]
        if verified["head"]["state_digest"] not in ledger_digests:
            return "diverged"
        while verified["head"]["state_digest"] != self.ledger.head()["state_digest"]:
            publisher_digest = verified["head"]["state_digest"]
            nxt = next(
                (item for item in self.ledger.log.entries if item["checkpoint"]["previous_state_digest"] == publisher_digest),
                None,
            )
            if nxt is None:
                return "diverged"
            published = self.publisher.submit(nxt, f"reconcile-{nxt['checkpoint']['state_digest'][:12]}")
            if published["status"] != "accepted":
                return "diverged"
            self.audit.record(
                actor="owner-1",
                action="publisher_prefix_catchup",
                before={"publisher_digest": publisher_digest},
                after={"state_digest": nxt["checkpoint"]["state_digest"]},
                key_id=fingerprint_of(key),
                result="caught_up",
                reason="verified_prefix_only",
            )
            verified = self.publisher.store.verify(key.public_key())
        return "matched"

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

    def diagnose(self) -> dict:
        """Read-only view. It does not publish, move the pin, or replace trust files."""
        report = {
            "authority_id": "",
            "domain": DOMAIN,
            "revision": 0,
            "generation": 0,
            "ledger": "unread",
            "publisher": "unread",
            "pin": "unread",
            "revocations": [],
            "key_status": "unread",
            "freshness_proven": False,
            "freshness_source": "none",
            "resists_local_admin": False,
            "security_boundary": "single_host_development_not_admin_proof",
            "recovery_class": "unsafe",
            "recovery_needed": True,
            "status": RECOVERY_REQUIRED,
            "commit_phase": "unknown",
            "directory_fsync": "not_equivalent",
            "checked_at_is_freshness_proof": False,
        }
        phase_path = self.root / "commit_phase.json"
        if phase_path.is_file():
            try:
                report["commit_phase"] = json.loads(phase_path.read_text(encoding="utf-8")).get("phase", "unknown")
            except json.JSONDecodeError:
                report["commit_phase"] = "unreadable"
        record = self.keys.public_record("authority")
        if record is None or record.get("revoked") or record.get("purpose") != "development":
            report["key_status"] = "unavailable"
            report["recovery_class"] = "unsafe"
            self.status_name = RECOVERY_REQUIRED
            return report
        report["key_status"] = "development"
        report["authority_id"] = record["fingerprint"]
        try:
            key = self.keys.load("authority")
            self.ledger = AuthorityLedger.load(self.root / "ledger.json", key, DOMAIN)
            head = self.ledger.head()
        except (IsolatedMigrationError, json.JSONDecodeError, OSError, UnicodeError):
            report["ledger"] = "damaged"
            report["recovery_class"] = "human"
            self.status_name = RECOVERY_REQUIRED
            return report
        report["ledger"] = "verified"
        report["revision"] = int(head["authority_revision"])
        report["generation"] = int(head["generation"])
        report["revocations"] = list(head["revocations"])
        report["domain"] = str(head["trust_domain_id"])
        store = CheckpointStore(self.root / "publisher")
        try:
            verified = store.verify(key.public_key())
        except (IsolatedMigrationError, json.JSONDecodeError, OSError, UnicodeError):
            report["publisher"] = "damaged"
            report["recovery_class"] = "human"
            self.status_name = RECOVERY_REQUIRED
            return report
        if store.forks():
            report["publisher"] = "forked"
            report["recovery_class"] = "human"
            self.status_name = FORKED
            return report
        publisher_digest = None if verified["head"] is None else verified["head"]["state_digest"]
        report["publisher"] = "verified" if publisher_digest else "empty"
        try:
            pin = self.pin.read()
        except json.JSONDecodeError:
            report["pin"] = "damaged"
            report["recovery_class"] = "human"
            self.status_name = RECOVERY_REQUIRED
            return report
        if pin is None:
            report["pin"] = "missing"
            report["recovery_class"] = "human"
            self.status_name = RECOVERY_REQUIRED
            return report
        report["pin"] = "present"
        ledger_digests = [item["checkpoint"]["state_digest"] for item in self.ledger.log.entries]
        same_head = publisher_digest == head["state_digest"] == pin["last_accepted_state_digest"]
        if same_head and int(pin["last_accepted_revision"]) == int(head["authority_revision"]):
            report["status"] = TRUSTED
            report["recovery_needed"] = False
            report["recovery_class"] = "none"
            self.status_name = TRUSTED
            return report
        pin_behind = int(pin["last_accepted_revision"]) < int(head["authority_revision"])
        revocations_kept = set(pin["revocations"]).issubset(set(head["revocations"]))
        if same_head is False and publisher_digest == head["state_digest"] and pin_behind and revocations_kept:
            report["recovery_class"] = "automatic"
            report["status"] = RECOVERY_REQUIRED
            self.status_name = RECOVERY_REQUIRED
            return report
        if publisher_digest in ledger_digests and publisher_digest != head["state_digest"] and revocations_kept:
            report["recovery_class"] = "automatic"
            report["status"] = RECOVERY_REQUIRED
            self.status_name = RECOVERY_REQUIRED
            return report
        if int(head["authority_revision"]) < int(pin["last_accepted_revision"]):
            report["status"] = STALE
            report["recovery_class"] = "human"
            self.status_name = STALE
            return report
        report["recovery_class"] = "human"
        self.status_name = RECOVERY_REQUIRED
        return report

    def _phase(self, name: str, detail: dict) -> None:
        """Record the commit phase. Replacing the file is not a power-loss proof."""
        self.commit_phase = name
        temporary = self.root / "commit_phase.tmp"
        payload = json.dumps(
            {"phase": name, "detail": detail, "directory_fsync": "not_equivalent"},
            sort_keys=True,
        ).encode("utf-8")
        with temporary.open("wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, self.root / "commit_phase.json")

    def _acquire_lock(self) -> None:
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
        try:
            fd = os.open(str(self.root / "commit.lock"), flags)
        except FileExistsError as exc:
            raise IsolatedMigrationError("commit_conflict", committed=False) from exc
        os.close(fd)

    def _release_lock(self) -> None:
        lock = self.root / "commit.lock"
        if lock.is_file():
            lock.unlink()


def fingerprint_of(key) -> str:
    from cognitive_memory.storage.trust_authority_protocol import fingerprint
    return fingerprint(key)
