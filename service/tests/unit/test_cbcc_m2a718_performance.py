# -*- coding: utf-8 -*-
"""Measured checkpoint costs. These figures are not estimates."""
from __future__ import annotations

import json
import time
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cognitive_memory.storage.trust_authority_protocol import AuthorityLog, checkpoint_body


def _percentiles(samples: list[float]) -> dict:
    ordered = sorted(samples)
    def pick(fraction: float) -> float:
        index = min(len(ordered) - 1, max(0, int(round(fraction * (len(ordered) - 1)))))
        return ordered[index]
    return {"p50_ms": pick(0.50) * 1000, "p95_ms": pick(0.95) * 1000, "p99_ms": pick(0.99) * 1000, "rounds": len(samples)}


def _append(log: AuthorityLog, revision: int, previous: str) -> str:
    body = checkpoint_body(
        trust_domain_id=log.trust_domain_id,
        authority_id=log.authority_id,
        authority_revision=revision,
        generation=revision,
        registry_digest=f"{revision:064x}"[-64:],
        revocations=[],
        previous_state_digest=previous,
        issued_at="2026-11-16T00:00:00Z",
        expires_at="2026-11-17T00:00:00Z",
        key_id=log.authority_id,
        node_id="node-a",
        principal_id="owner-1",
    )
    entry = log.append(body)
    return entry["checkpoint"]["state_digest"]


class PerformanceTests(unittest.TestCase):
    def test_measure_history_verification(self) -> None:
        key = Ed25519PrivateKey.generate()
        log = AuthorityLog("personal-domain", key)
        previous = "0" * 64
        started = time.perf_counter()
        for revision in range(1, 10001):
            previous = _append(log, revision, previous)
        publish_seconds = time.perf_counter() - started
        raw = log.export_history()
        samples = []
        for _ in range(7):
            moment = time.perf_counter()
            verified = AuthorityLog.verify_history(raw, key.public_key())
            samples.append(time.perf_counter() - moment)
            self.assertEqual(verified["count"], 10000)
        one = []
        entry_raw = json.dumps(log.entries[-1]).encode("utf-8")
        for _ in range(21):
            moment = time.perf_counter()
            AuthorityLog.verify_history(log.export_history() if False else _slice(log, 1), key.public_key())
            one.append(time.perf_counter() - moment)
        pin_samples = []
        head = log.head()["state_digest"]
        for _ in range(21):
            moment = time.perf_counter()
            self.assertEqual(head, log.head()["state_digest"])
            pin_samples.append(time.perf_counter() - moment)
        short = _slice(log, 1000)
        short_samples = []
        for _ in range(7):
            moment = time.perf_counter()
            self.assertEqual(AuthorityLog.verify_history(short, key.public_key())["count"], 1000)
            short_samples.append(time.perf_counter() - moment)
        result = {
            "kind": "measured",
            "publish_10000_seconds": publish_seconds,
            "verify_1": _percentiles(one),
            "verify_1000": _percentiles(short_samples),
            "verify_10000": _percentiles(samples),
            "pin_compare": _percentiles(pin_samples),
            "history_bytes": len(raw),
        }
        Path(r"C:\Users\残月Y\AppData\Local\Temp\m2a718-perf.json").write_text(json.dumps(result), encoding="utf-8")
        self.assertGreater(result["verify_10000"]["p50_ms"], 0)
        self.assertGreater(len(entry_raw), 32)


def _slice(log: AuthorityLog, count: int) -> bytes:
    from cognitive_memory.storage.trust_authority_protocol import PROTOCOL, canonical
    payload = {
        "protocol": PROTOCOL,
        "authority_id": log.authority_id,
        "trust_domain_id": log.trust_domain_id,
        "entries": log.entries[:count],
    }
    return canonical(payload)
