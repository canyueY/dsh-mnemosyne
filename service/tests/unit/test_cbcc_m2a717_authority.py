# -*- coding: utf-8 -*-
"""Architecture checks for TrustAuthorityProtocol v2. No production authority."""
from __future__ import annotations

import hashlib
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.trust_authority_protocol import (
    AuthorityClient,
    AuthorityLog,
    checkpoint_body,
    delegation_allowed,
    fingerprint,
    load_replaced_server,
    personal_threshold,
    quorum_met,
    team_threshold,
    transition,
)


def _body(log: AuthorityLog, **overrides):
    previous = log.head()["state_digest"] if log.head() else "0" * 64
    revision = 1 if log.head() is None else int(log.head()["authority_revision"]) + 1
    fields = {
        "trust_domain_id": log.trust_domain_id,
        "authority_id": log.authority_id,
        "authority_revision": revision,
        "generation": revision,
        "registry_digest": "a" * 64,
        "revocations": [],
        "previous_state_digest": previous,
        "issued_at": "2026-11-16T00:00:00Z",
        "expires_at": "2026-11-17T00:00:00Z",
        "key_id": log.authority_id,
        "node_id": "node-personal",
        "principal_id": "owner-1",
    }
    fields.update(overrides)
    return checkpoint_body(**fields)


class AuthorityArchitectureTests(unittest.TestCase):
    def test_history_survives_a_server_replacement(self) -> None:
        key = Ed25519PrivateKey.generate()
        first = AuthorityLog("personal-domain", key)
        first.append(_body(first))
        first.append(_body(first, registry_digest="b" * 64, revocations=["fp-1"]))
        raw = first.export_history()
        self.assertNotIn(b"hostname", raw)
        moved = load_replaced_server(raw, key.public_key())
        self.assertEqual(moved["authority_id"], fingerprint(key))
        self.assertEqual(moved["count"], 2)
        self.assertEqual(moved["head"]["state_digest"], first.head()["state_digest"])

    def test_pinned_client_rejects_a_rewound_log_only(self) -> None:
        key = Ed25519PrivateKey.generate()
        log = AuthorityLog("personal-domain", key)
        log.append(_body(log))
        early = log.export_history()
        log.append(_body(log, registry_digest="b" * 64, revocations=["fp-1"]))
        full = log.export_history()
        client = AuthorityClient(key.public_key())
        client.accept(full)
        rewound = client.judge(early)
        self.assertEqual(rewound["reason"], "authority_rolled_back")
        self.assertFalse(rewound["high_risk_allowed"])
        fresh = AuthorityClient(key.public_key())
        self.assertTrue(fresh.judge(early)["high_risk_allowed"])
        rolled_pin = AuthorityClient(key.public_key())
        rolled_pin.accept(early)
        dual = rolled_pin.judge(early)
        self.assertEqual(dual["reason"], "authority_agrees")
        self.assertFalse(dual["production_boundary"])

    def test_personal_quorum_is_not_forced_to_two_people(self) -> None:
        key = Ed25519PrivateKey.generate()
        other = Ed25519PrivateKey.generate()
        payload = b"checkpoint"
        signature = __import__("base64").b64encode(key.sign(payload)).decode("ascii")
        keys = {fingerprint(key): key.public_key(), fingerprint(other): other.public_key()}
        one = {fingerprint(key): signature}
        self.assertTrue(quorum_met(one, payload, keys, personal_threshold()))
        self.assertFalse(quorum_met(one, payload, keys, team_threshold()))
        self.assertEqual(personal_threshold(), 1)

    def test_revoked_and_delegated_admin_stay_closed(self) -> None:
        with self.assertRaises(IsolatedMigrationError):
            transition("REVOKED", "ACTIVE")
        self.assertEqual(transition("ACTIVE", "REVOKED"), "REVOKED")
        with self.assertRaises(IsolatedMigrationError) as delegated:
            delegation_allowed({"scope": "trust_authority_admin", "depth": 1, "max_depth": 2, "target_role": "agent"})
        self.assertEqual(str(delegated.exception), "delegation_scope_rejected")
        delegation_allowed({"scope": "bank_read", "depth": 1, "max_depth": 2, "target_role": "agent"})

    def test_unreachable_authority_and_production_domain_fail_closed(self) -> None:
        key = Ed25519PrivateKey.generate()
        client = AuthorityClient(key.public_key(), pinned_digest="a" * 64)
        offline = client.judge(None, failure="authority_unavailable")
        self.assertEqual(offline["status"], "RECOVERY_REQUIRED")
        self.assertFalse(offline["high_risk_allowed"])
        with self.assertRaises(IsolatedMigrationError):
            AuthorityLog("mnemosyne_037_production", key)
        source = Path(__file__).resolve().parents[2] / "src" / "cognitive_memory" / "storage"
        admitted = (source / "admitted_037.py").read_bytes()
        production = (source / "production_037.py").read_bytes()
        self.assertEqual(hashlib.sha256(admitted).hexdigest(), "a3f0589ec3ad34748741a0f8eba196b5c2ce77848d89802bf444f03a7cb38b97")
        self.assertEqual(hashlib.sha256(production).hexdigest(), "889901f657caaaeb399b342fe49c5555ca5108cba4828335b49974ee5955e6fe")
        self.assertNotIn(b"trust_authority_protocol", admitted)
        self.assertNotIn(b"trust_authority_protocol", production)
