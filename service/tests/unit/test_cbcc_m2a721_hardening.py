# -*- coding: utf-8 -*-
"""Fault lab, operations, adapters, and measured timing for the single-host authority."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import tracemalloc
import unittest
from pathlib import Path

from cognitive_memory.storage.authority_ledger import AuthorityLedger
from cognitive_memory.storage.business_rehearsal import ServiceAdapter
from cognitive_memory.storage.host_ops import audit_report, checkpoint_inspect, doctor_report, recover, refuse_production_root, status_report, verify_report
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.single_host import DOMAIN, SingleHost
from cognitive_memory.storage.trust_authority_protocol import AuthorityLog, checkpoint_body
from cognitive_memory.storage.trust_client_api import (
    EXPIRED,
    FORKED,
    RECOVERY_REQUIRED,
    REVOKED,
    STALE,
    TRUSTED,
    UNTRUSTED,
)
from cognitive_memory.storage.trust_decision import FRESHNESS_REQUIRED, HIGH_ASSURANCE, LOCAL_VERIFIED


def _host(tmp: Path) -> tuple[SingleHost, Path]:
    root = tmp / "trust"
    host = SingleHost(root)
    host.initialize()
    return host, root


def _child(root: Path, crash: str) -> int:
    env = os.environ.copy()
    service = Path(__file__).resolve().parents[2]
    env["PYTHONPATH"] = str(service / "src")
    completed = subprocess.run(
        [sys.executable, str(Path(__file__).with_name("m2a721_worker.py")), str(root), crash],
        cwd=str(service),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    return completed.returncode


def _percentile(samples: list[float], percent: float) -> float:
    ordered = sorted(samples)
    index = min(len(ordered) - 1, max(0, int(round((percent / 100) * (len(ordered) - 1)))))
    return ordered[index]


class FaultLabTests(unittest.TestCase):
    def test_f01_real_publisher_damage_is_not_rewritten(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            host, root = _host(Path(raw))
            path = root / "publisher" / "checkpoints.jsonl"
            damaged = path.read_bytes() + b"\nF01-REAL-DAMAGE"
            path.write_bytes(damaged)
            self.assertEqual(SingleHost(root).start(), RECOVERY_REQUIRED)
            self.assertEqual(path.read_bytes(), damaged)
            self.assertIn(b"F01-REAL-DAMAGE", path.read_bytes())
            self.assertNotEqual(host.client.verify_freshness(), TRUSTED)

    def test_f02_truncated_checkpoint_file_stays_truncated(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            _host_unused, root = _host(Path(raw))
            path = root / "publisher" / "checkpoints.jsonl"
            damaged = path.read_bytes()[:12]
            path.write_bytes(damaged)
            self.assertEqual(SingleHost(root).start(), RECOVERY_REQUIRED)
            self.assertEqual(path.read_bytes(), damaged)

    def test_f03_partial_ledger_is_recovery(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            _host_unused, root = _host(Path(raw))
            (root / "ledger.json").write_bytes(b"{")
            self.assertEqual(SingleHost(root).start(), RECOVERY_REQUIRED)

    def test_f04_corrupt_pin_is_recovery(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            _host_unused, root = _host(Path(raw))
            (root / "pin.json").write_text("{", encoding="utf-8")
            self.assertEqual(SingleHost(root).start(), RECOVERY_REQUIRED)

    def test_f05_old_ledger_alone_stays_stale(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            host, root = _host(Path(raw))
            backup = Path(raw) / "backup"
            shutil.copytree(root, backup)
            self.assertEqual(host.revoke_node("node-old"), TRUSTED)
            shutil.copyfile(backup / "ledger.json", root / "ledger.json")
            restarted = SingleHost(root)
            self.assertEqual(restarted.start(), STALE)
            pin = json.loads((root / "pin.json").read_text(encoding="utf-8"))
            self.assertIn("node-old", pin["revocations"])
            self.assertNotIn("node-old", restarted.revoked_ids())

    def test_f06_old_publisher_catches_up_without_dropping_revocation(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            host, root = _host(Path(raw))
            backup = Path(raw) / "backup"
            shutil.copytree(root, backup)
            self.assertEqual(host.revoke_node("node-old"), TRUSTED)
            shutil.rmtree(root / "publisher")
            shutil.copytree(backup / "publisher", root / "publisher")
            before = (root / "publisher" / "checkpoints.jsonl").read_bytes()
            restarted = SingleHost(root)
            self.assertEqual(restarted.start(), TRUSTED)
            self.assertIn("node-old", restarted.revoked_ids())
            self.assertGreater((root / "publisher" / "checkpoints.jsonl").read_bytes(), before)

    def test_f07_old_pin_advances_and_keeps_revocation(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            host, root = _host(Path(raw))
            backup = Path(raw) / "backup"
            shutil.copytree(root, backup)
            self.assertEqual(host.revoke_node("node-old"), TRUSTED)
            shutil.copyfile(backup / "pin.json", root / "pin.json")
            restarted = SingleHost(root)
            self.assertEqual(restarted.start(), TRUSTED)
            pin = json.loads((root / "pin.json").read_text(encoding="utf-8"))
            self.assertIn("node-old", pin["revocations"])

    def test_f08_ledger_publisher_mismatch_is_not_trusted(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            host, root = _host(Path(raw))
            backup = Path(raw) / "backup"
            shutil.copytree(root, backup)
            self.assertEqual(host.revoke_node("node-old"), TRUSTED)
            shutil.copyfile(backup / "ledger.json", root / "ledger.json")
            restarted = SingleHost(root)
            self.assertNotEqual(restarted.start(), TRUSTED)
            self.assertNotIn("node-old", restarted.revoked_ids())

    def test_f09_bad_signature_is_not_rewritten(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            _host_unused, root = _host(Path(raw))
            path = root / "publisher" / "checkpoints.jsonl"
            row = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
            row["signature"] = "aaaa"
            damaged = (json.dumps(row) + "\n").encode("utf-8")
            path.write_bytes(damaged)
            self.assertEqual(SingleHost(root).start(), RECOVERY_REQUIRED)
            self.assertEqual(path.read_bytes(), damaged)

    def test_f10_forged_digest_is_not_rewritten(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            _host_unused, root = _host(Path(raw))
            path = root / "publisher" / "checkpoints.jsonl"
            row = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
            row["checkpoint"]["state_digest"] = "ab" * 32
            damaged = (json.dumps(row) + "\n").encode("utf-8")
            path.write_bytes(damaged)
            self.assertEqual(SingleHost(root).start(), RECOVERY_REQUIRED)
            self.assertEqual(path.read_bytes(), damaged)

    def test_f11_history_fork_is_not_trusted(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            host, root = _host(Path(raw))
            self.assertEqual(host.revoke_node("node-old"), TRUSTED)
            path = root / "publisher" / "checkpoints.jsonl"
            first = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
            key = host.keys.load("authority")
            log = AuthorityLog(DOMAIN, key)
            log.entries = [first]
            body = checkpoint_body(
                trust_domain_id=DOMAIN,
                authority_id=log.authority_id,
                authority_revision=2,
                generation=2,
                registry_digest=f"{2:064d}",
                revocations=["fork-node"],
                previous_state_digest=first["checkpoint"]["state_digest"],
                issued_at="2026-11-16T00:00:00Z",
                expires_at="2027-11-16T00:00:00Z",
                key_id=log.authority_id,
                node_id="node-fork",
                principal_id="owner-1",
            )
            sibling = log.append(body)
            damaged = path.read_bytes() + (json.dumps(sibling) + "\n").encode("utf-8")
            path.write_bytes(damaged)
            self.assertEqual(SingleHost(root).start(), RECOVERY_REQUIRED)
            self.assertEqual(path.read_bytes(), damaged)

    def test_f12_exit_before_commit_does_not_revoke(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            _host_unused, root = _host(Path(raw))
            self.assertEqual(_child(root, "exit_before"), 71)
            restarted = SingleHost(root)
            self.assertEqual(restarted.start(), TRUSTED)
            self.assertNotIn("node-old", restarted.revoked_ids())

    def test_f13_exit_during_commit_does_not_revoke(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            _host_unused, root = _host(Path(raw))
            self.assertEqual(_child(root, "exit_during"), 72)
            self.assertEqual((root / "ledger.tmp").read_bytes(), b"{")
            restarted = SingleHost(root)
            self.assertEqual(restarted.start(), TRUSTED)
            self.assertNotIn("node-old", restarted.revoked_ids())

    def test_f14_exit_after_commit_keeps_revocation(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            _host_unused, root = _host(Path(raw))
            self.assertEqual(_child(root, "exit_after"), 73)
            restarted = SingleHost(root)
            self.assertEqual(restarted.start(), TRUSTED)
            self.assertIn("node-old", restarted.revoked_ids())
            self.assertEqual(restarted.client.verify_node("node-old"), REVOKED)

    def test_f15_interrupted_rotation_does_not_inherit(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            host, root = _host(Path(raw))
            self.assertEqual(host.rotate_authority(crash="during_rotation"), RECOVERY_REQUIRED)
            self.assertFalse((root / "rotation.json").exists())
            self.assertEqual(SingleHost(root).start(), RECOVERY_REQUIRED)
            self.assertEqual(SingleHost(root).diagnose()["recovery_class"], "unsafe")

    def test_f16_inprocess_revoke_interrupt_survives_restart(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            host, root = _host(Path(raw))
            self.assertEqual(host.revoke_node("node-old", crash="after_ledger"), RECOVERY_REQUIRED)
            restarted = SingleHost(root)
            self.assertEqual(restarted.start(), TRUSTED)
            self.assertIn("node-old", restarted.revoked_ids())

    def test_f17_audit_failure_does_not_revoke(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            host, root = _host(Path(raw))
            host.audit.fail = True
            with self.assertRaises(IsolatedMigrationError) as caught:
                host.revoke_node("node-old")
            self.assertEqual(str(caught.exception), "audit_failed")
            self.assertNotIn("node-old", host.revoked_ids())
            self.assertNotIn("node-old", json.loads((root / "ledger.json").read_text(encoding="utf-8"))["entries"][-1]["checkpoint"]["revocations"])

    def test_f18_lock_conflict_does_not_revoke(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            host, root = _host(Path(raw))
            other = SingleHost(root)
            self.assertEqual(other.start(), TRUSTED)
            host._acquire_lock()
            try:
                with self.assertRaises(IsolatedMigrationError) as caught:
                    other.revoke_node("node-old")
                self.assertEqual(str(caught.exception), "commit_conflict")
            finally:
                host._release_lock()
            self.assertNotIn("node-old", other.revoked_ids())

    def test_f19_simulated_enospc_does_not_apply_revocation(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            host, _root = _host(Path(raw))
            original = Path.write_bytes

            def full(self, data):
                if str(self).endswith(".tmp"):
                    raise OSError(28, "No space left on device")
                return original(self, data)

            Path.write_bytes = full
            try:
                self.assertEqual(host.revoke_node("node-old"), TRUSTED)
            finally:
                Path.write_bytes = original
            self.assertNotIn("node-old", host.revoked_ids())

    def test_f20_recovery_interrupted_twice_keeps_revocation(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            _host_unused, root = _host(Path(raw))
            self.assertEqual(_child(root, "exit_after"), 73)
            self.assertEqual(_child(root, "during_pin_advance"), 74)
            self.assertEqual(_child(root, "during_pin_advance"), 74)
            restarted = SingleHost(root)
            self.assertEqual(restarted.start(), TRUSTED)
            self.assertIn("node-old", restarted.revoked_ids())

    def test_f21_duplicate_publish_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            host, root = _host(Path(raw))
            path = root / "publisher" / "checkpoints.jsonl"
            before = path.read_bytes()
            entry = host.ledger.log.entries[-1]
            first = host.publisher.submit(entry, "repeat-init")
            second = host.publisher.submit(entry, "repeat-init")
            self.assertEqual(first["reason"], "idempotent")
            self.assertEqual(second["reason"], "idempotent")
            self.assertEqual(path.read_bytes(), before)

    def test_f22_concurrent_revoke_keeps_a_readable_ledger(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            host, root = _host(Path(raw))
            errors: list[str] = []

            def go(node: str) -> None:
                try:
                    host.revoke_node(node)
                except IsolatedMigrationError as exc:
                    errors.append(str(exc))

            threads = [threading.Thread(target=go, args=(name,)) for name in ("node-a", "node-b")]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            self.assertTrue(all(item == "commit_conflict" for item in errors))
            reloaded = AuthorityLedger.load(root / "ledger.json", host.keys.load("authority"), DOMAIN)
            self.assertIsNotNone(reloaded.head())

    def test_f23_stale_cache_cannot_hide_revocation(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            host, _root = _host(Path(raw))
            adapter = ServiceAdapter(host, "core")
            adapter.remember("node-old", TRUSTED)
            self.assertEqual(host.revoke_node("node-old"), TRUSTED)
            self.assertEqual(adapter.cached_identity("node-old"), REVOKED)

    def test_f24_full_local_restore_is_not_detected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            host, root = _host(Path(raw))
            backup = Path(raw) / "backup"
            shutil.copytree(root, backup)
            self.assertEqual(host.revoke_node("node-old"), TRUSTED)
            shutil.rmtree(root)
            shutil.copytree(backup, root)
            restarted = SingleHost(root)
            self.assertEqual(restarted.start(), TRUSTED)
            decision = restarted.client.decision()
            self.assertFalse(decision.freshness_proven)
            self.assertFalse(decision.resists_local_admin)
            self.assertTrue(decision.local_copies_consistent)
            self.assertNotIn("node-old", restarted.revoked_ids())
            self.assertEqual(restarted.client.verify_freshness(), "NOT_PROVEN")


class SemanticsAndOpsTests(unittest.TestCase):
    def test_policies_do_not_treat_local_agreement_as_freshness(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            host, root = _host(Path(raw))
            decision = host.client.decision()
            self.assertTrue(decision.local_copies_consistent)
            self.assertTrue(decision.signature_valid)
            self.assertFalse(decision.freshness_proven)
            self.assertEqual(decision.freshness_source, "none")
            self.assertFalse(decision.resists_local_admin)
            self.assertNotEqual(decision.checked_at, "")
            self.assertTrue(host.client.decide("status").allowed)
            freshness = host.client.decide("high_risk")
            self.assertFalse(freshness.allowed)
            self.assertIn("freshness_not_proven", freshness.reason_codes)
            assurance = host.client.decide("high_assurance")
            self.assertFalse(assurance.allowed)
            self.assertFalse(assurance.resists_local_admin)
            self.assertIn("admin_boundary_not_met", assurance.reason_codes)
            downgraded = host.client.decide("high_risk", requested=LOCAL_VERIFIED)
            self.assertFalse(downgraded.allowed)
            self.assertIn("policy_downgrade_rejected", downgraded.reason_codes)
            self.assertIsNone(host.client.require_trust())
            with self.assertRaises(IsolatedMigrationError):
                host.client.require_trust(policy=FRESHNESS_REQUIRED)
            with self.assertRaises(IsolatedMigrationError):
                host.client.require_trust(policy=HIGH_ASSURANCE)
            self.assertEqual(host.client.verify_freshness(), "NOT_PROVEN")
            pin_before = (root / "pin.json").read_bytes()
            report = status_report(root)
            self.assertEqual((root / "pin.json").read_bytes(), pin_before)
            self.assertEqual(report["status"], TRUSTED)
            self.assertFalse(report["freshness_proven"])
            self.assertFalse(verify_report(root)["freshness_allowed"])
            self.assertTrue(doctor_report(root)["writable"])
            self.assertFalse(checkpoint_inspect(root)["damaged"])
            self.assertGreaterEqual(audit_report(root)["count"], 1)
            with self.assertRaises(IsolatedMigrationError):
                refuse_production_root(Path(r"C:\Users\x\AppData\Local\Mnemosyne Memory Bank\trust"))

    def test_authorized_recovery_previews_before_writing(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            host, root = _host(Path(raw))
            self.assertEqual(host.revoke_node("node-old", crash="after_ledger"), RECOVERY_REQUIRED)
            pin_before = (root / "pin.json").read_bytes()
            preview = recover(root, confirm=False)
            self.assertFalse(preview["applied"])
            self.assertEqual(preview["recovery_class"], "automatic")
            self.assertEqual((root / "pin.json").read_bytes(), pin_before)
            applied = recover(root, confirm=True)
            self.assertTrue(applied["applied"])
            self.assertIn("node-old", applied["revocations"])

    def test_adapters_fail_closed(self) -> None:
        source = Path(__file__).resolve().parents[2] / "src" / "cognitive_memory" / "storage" / "business_rehearsal.py"
        text = source.read_text(encoding="utf-8")
        self.assertNotIn("dispatcher", text)
        self.assertNotIn("Claim", text)
        with tempfile.TemporaryDirectory() as raw:
            host, _root = _host(Path(raw))
            for name in ("core", "cbcc", "tms", "agent"):
                adapter = ServiceAdapter(host, name)
                normal = adapter.authorize("identity", "node-live")
                self.assertTrue(normal.allowed)
                host.revoke_node("node-old")
                revoked = adapter.authorize("identity", "node-old")
                self.assertFalse(revoked.allowed)
                expired = adapter.authorize("grant", "owner-1", expires_at="2026-11-01T00:00:00Z", now="2026-11-16T00:00:00Z")
                self.assertFalse(expired.allowed)
                self.assertEqual(host.client.verify_grant("owner-1", expires_at="2026-11-01T00:00:00Z", now="2026-11-16T00:00:00Z"), EXPIRED)
                delegation = adapter.authorize("delegation", "trust_authority_admin")
                self.assertFalse(delegation.allowed)
                self.assertEqual(host.client.verify_delegation("trust_authority_admin"), UNTRUSTED)
                host.status_name = RECOVERY_REQUIRED
                unavailable = adapter.authorize("identity", "node-live")
                self.assertFalse(unavailable.allowed)
                host.status_name = STALE
                self.assertFalse(adapter.authorize("identity", "node-live").allowed)
                host.status_name = FORKED
                self.assertFalse(adapter.authorize("identity", "node-live").allowed)
                host.status_name = RECOVERY_REQUIRED
                self.assertFalse(adapter.authorize("identity", "node-live").allowed)
                host.status_name = TRUSTED
                fresh = ServiceAdapter(host, name, policy=FRESHNESS_REQUIRED)
                self.assertFalse(fresh.authorize("identity", "node-live").allowed)
                downgraded = fresh.authorize("identity", "node-live", requested=LOCAL_VERIFIED)
                self.assertFalse(downgraded.allowed)
                self.assertIn("policy_downgrade_rejected", downgraded.reason_codes)

    def test_measured_operations(self) -> None:
        samples: dict[str, list[float]] = {name: [] for name in ("init", "status", "identity", "revocation", "publish", "diagnose")}
        exceptions = 0
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            tracemalloc.start()
            for index in range(100):
                started = time.perf_counter()
                try:
                    host = SingleHost(base / f"init-{index}")
                    host.initialize()
                except Exception:
                    exceptions += 1
                    continue
                samples["init"].append((time.perf_counter() - started) * 1000)
            host, root = _host(base / "measure")
            for _ in range(1000):
                started = time.perf_counter()
                host.client.get_trust_status()
                samples["status"].append((time.perf_counter() - started) * 1000)
                started = time.perf_counter()
                host.client.verify_node("node-live")
                samples["identity"].append((time.perf_counter() - started) * 1000)
                started = time.perf_counter()
                host.client.verify_revocation("node-live")
                samples["revocation"].append((time.perf_counter() - started) * 1000)
            before = _tree_size(root)
            for index in range(100):
                started = time.perf_counter()
                try:
                    host.revoke_node(f"node-{index}")
                except Exception:
                    exceptions += 1
                samples["publish"].append((time.perf_counter() - started) * 1000)
            growth = _tree_size(root) - before
            for _ in range(100):
                started = time.perf_counter()
                host.diagnose()
                samples["diagnose"].append((time.perf_counter() - started) * 1000)
            loop_started = time.perf_counter()
            cycles = 0
            while time.perf_counter() - loop_started < 30:
                cycle = SingleHost(root)
                cycle.start()
                cycle.shutdown()
                cycle.diagnose()
                cycles += 1
            elapsed = time.perf_counter() - loop_started
            _current, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            summary = {
                name: {
                    "n": len(values),
                    "p50_ms": round(_percentile(values, 50), 3),
                    "p95_ms": round(_percentile(values, 95), 3),
                    "p99_ms": round(_percentile(values, 99), 3),
                    "max_ms": round(max(values), 3),
                }
                for name, values in samples.items()
                if values
            }
            summary["file_growth_bytes"] = growth
            summary["peak_memory_bytes"] = peak
            summary["exceptions"] = exceptions
            summary["stability_cycles"] = cycles
            summary["stability_wall_seconds"] = round(elapsed, 3)
            summary["stability_completed"] = elapsed >= 30
            target = base / "perf.json"
            target.write_text(json.dumps(summary), encoding="utf-8")
            print("M2A721_PERF " + target.read_text(encoding="utf-8"))
            self.assertEqual(exceptions, 0)
            self.assertGreaterEqual(elapsed, 30)
            self.assertGreater(cycles, 0)
            self.assertEqual(summary["init"]["n"], 100)
            self.assertEqual(summary["status"]["n"], 1000)
            self.assertEqual(summary["publish"]["n"], 100)


def _tree_size(root: Path) -> int:
    return sum(item.stat().st_size for item in root.rglob("*") if item.is_file())


if __name__ == "__main__":
    unittest.main()
