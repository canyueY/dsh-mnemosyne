# -*- coding: utf-8 -*-
"""Backup integrity and restore proof for 037. A matching SHA-256 is not enough."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
import time
from datetime import datetime
from pathlib import Path

from cognitive_memory.storage.isolated_037 import (
    INDEX_NAME,
    TARGET,
    IsolatedMigrationError,
    _inspect,
    _precondition,
)
from cognitive_memory.storage.production_guard import (
    file_identity,
    is_reparse_point,
    sha256_file,
    space_budget,
    volume_free_bytes,
    volume_serial,
)

KEY_TABLES = (
    "events",
    "outbox",
    "inbox",
    "tms_beliefs",
    "tms_justifications",
    "claims",
    "evidences",
    "memory_banks",
    "idempotency_keys",
    "agent_grants",
)


def content_digest(path: Path, *, immutable: bool = False) -> str:
    """Digest of business content. The 037 index and migration row are excluded."""
    conn = _connect_ro(path, immutable=immutable)
    try:
        present = {
            str(row[0])
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        counts = {}
        structures = {}
        for name in KEY_TABLES:
            if name not in present:
                continue
            counts[name] = int(conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0])
            structures[name] = [
                [str(col[1]), str(col[2]), int(col[3]), int(col[5] or 0)]
                for col in conn.execute(f"PRAGMA table_info({name})")
            ]
        migrations = [
            str(row[0])
            for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")
            if str(row[0]) != TARGET
        ]
        indexes = [
            str(row[0])
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index' AND name != ? ORDER BY name",
                (INDEX_NAME,),
            )
        ]
        cursor = hashlib.sha256()
        if "events" in present:
            for row in conn.execute("SELECT event_id, recorded_at FROM events ORDER BY recorded_at, event_id"):
                cursor.update(json.dumps([row[0], row[1]], ensure_ascii=False).encode("utf-8"))
                cursor.update(b"\n")
        payload = {
            "counts": counts,
            "cursor_sha256": cursor.hexdigest(),
            "indexes": indexes,
            "migrations": migrations,
            "structures": structures,
        }
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()
    finally:
        conn.close()


def assert_space(database_path: Path, backup_path: Path, restore_parent: Path) -> dict:
    """Charge the restore copy to the volume that will hold it."""
    database_path = Path(database_path)
    backup_path = Path(backup_path)
    restore_parent = Path(restore_parent)
    database_bytes = int(database_path.stat().st_size)
    backup_bytes = int(backup_path.stat().st_size)
    restore_bytes = backup_bytes
    database_volume = volume_serial(database_path)
    backup_volume = volume_serial(backup_path)
    restore_volume = volume_serial(restore_parent)
    charges = space_budget(
        database_bytes=database_bytes,
        backup_bytes=backup_bytes,
        restore_bytes=restore_bytes,
        database_volume=database_volume,
        backup_volume=backup_volume,
        restore_volume=restore_volume,
    )
    frees = {}
    probes = {
        database_volume: database_path,
        backup_volume: backup_path,
        restore_volume: restore_parent / "space-probe",
    }
    for volume, probe in probes.items():
        if volume in charges:
            frees[volume] = volume_free_bytes(probe)
    short = {volume: charges[volume] for volume in charges if frees.get(volume, 0) < charges[volume]}
    report = {"charges": charges, "free": frees, "short": short}
    if short:
        raise IsolatedMigrationError("insufficient_space", committed=False, durable=report)
    return report


def enforce_backup_gate(
    *,
    target: Path,
    backup: Path,
    expected_sha256: str,
    expected_digest: str,
    backup_identity: dict,
    identify_open,
    restore_parent: Path | None = None,
    before_recheck=None,
    after_restore_file=None,
    during_first_read=None,
    fault: str | None = None,
) -> dict:
    """Prove the backup file, its bytes, and a restored copy. No permit is touched.

    ``fault`` cannot authorize execution. Any non-empty value fails during restore.
    """
    target = Path(target)
    backup = Path(backup)
    started = time.perf_counter()
    timings = {}
    if not backup.is_file():
        raise IsolatedMigrationError("backup_missing", committed=False)
    if is_reparse_point(backup):
        raise IsolatedMigrationError("reparse_point", committed=False)
    try:
        identity = _identity_view(backup)
    except OSError as exc:
        raise IsolatedMigrationError("backup_unreadable", committed=False) from exc
    if not _same_backup_identity(identity, backup_identity):
        raise IsolatedMigrationError(
            "backup_identity_mismatch",
            committed=False,
            durable={"actual": identity},
        )
    hashed = time.perf_counter()
    try:
        actual_sha = _hash_file(backup, during_first_read)
    except OSError as exc:
        raise IsolatedMigrationError("backup_unreadable", committed=False) from exc
    timings["sha256"] = round(time.perf_counter() - hashed, 3)
    if actual_sha != expected_sha256:
        raise IsolatedMigrationError("backup_sha256_mismatch", committed=False, durable={"actual": actual_sha})
    opened = time.perf_counter()
    _require_backup_database(backup, identity, identify_open)
    timings["integrity"] = round(time.perf_counter() - opened, 3)
    digested = time.perf_counter()
    backup_digest = content_digest(backup, immutable=True)
    target_digest = content_digest(target)
    timings["digest"] = round(time.perf_counter() - digested, 3)
    if backup_digest != expected_digest or target_digest != expected_digest:
        raise IsolatedMigrationError(
            "backup_digest_mismatch",
            committed=False,
            durable={"backup": backup_digest, "target": target_digest},
        )
    parent = Path(restore_parent) if restore_parent is not None else backup.parent
    try:
        free = volume_free_bytes(parent / "restore-probe")
    except OSError as exc:
        raise IsolatedMigrationError("backup_restore_failed", committed=False) from exc
    if free < backup.stat().st_size:
        raise IsolatedMigrationError(
            "insufficient_space",
            committed=False,
            durable={"free": free, "restore_bytes": backup.stat().st_size},
        )
    restored_at = time.perf_counter()
    try:
        restored_digest = _restore_and_digest(backup, parent, fault, after_restore_file)
    except IsolatedMigrationError:
        raise
    except OSError as exc:
        raise IsolatedMigrationError("backup_restore_failed", committed=False) from exc
    except sqlite3.Error as exc:
        raise IsolatedMigrationError("backup_restore_failed", committed=False) from exc
    timings["restore"] = round(time.perf_counter() - restored_at, 3)
    if restored_digest != backup_digest:
        raise IsolatedMigrationError("backup_restore_mismatch", committed=False)
    if before_recheck is not None:
        before_recheck()
    try:
        again = _identity_view(backup)
        again_sha = sha256_file(backup)
    except OSError as exc:
        raise IsolatedMigrationError("backup_unreadable", committed=False) from exc
    if again_sha != actual_sha or not _same_backup_identity(again, identity):
        raise IsolatedMigrationError(
            "backup_changed",
            committed=False,
            durable={"sha256": again_sha, "identity": again},
        )
    timings["total"] = round(time.perf_counter() - started, 3)
    return {
        "sha256": actual_sha,
        "digest": backup_digest,
        "integrity": "ok",
        "quick_check": "ok",
        "timings": timings,
        "identity": identity,
    }


def _require_backup_database(backup: Path, identity: dict, identify_open) -> None:
    try:
        conn = _connect_ro(backup, immutable=True)
    except sqlite3.Error as exc:
        raise IsolatedMigrationError("backup_not_restorable", committed=False) from exc
    try:
        if identify_open is None:
            raise IsolatedMigrationError("connection_handle_unavailable", committed=False)
        opened = identify_open(conn, backup)
        if (
            opened["file_index"] != identity["file_index"]
            or opened["volume_serial"] != identity["volume_serial"]
        ):
            raise IsolatedMigrationError("backup_identity_mismatch", committed=False, durable={"opened": opened})
        try:
            quick = conn.execute("PRAGMA quick_check").fetchone()[0]
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        except sqlite3.Error as exc:
            raise IsolatedMigrationError("backup_not_restorable", committed=False) from exc
        if quick != "ok" or integrity != "ok":
            raise IsolatedMigrationError(
                "backup_not_restorable",
                committed=False,
                durable={"quick_check": quick, "integrity": integrity},
            )
        state = _inspect(conn)
        if state["has_index"] or TARGET in state["applied"]:
            raise IsolatedMigrationError("backup_already_has_037", committed=False)
        try:
            _precondition(state)
        except IsolatedMigrationError as exc:
            if str(exc) == "forbidden_schema_present":
                raise IsolatedMigrationError("backup_forbidden_schema", committed=False, durable=exc.durable) from exc
            raise IsolatedMigrationError("backup_schema_mismatch", committed=False, durable=exc.durable) from exc
    finally:
        conn.close()


def _hash_file(path: Path, during_first_read) -> str:
    """Hash the backup. A callback can observe the open read; it cannot skip the hash."""
    if during_first_read is None:
        return sha256_file(path)
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        index = 0
        while True:
            during_first_read(index, handle)
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            index += 1
    return digest.hexdigest()


def _restore_and_digest(backup: Path, parent: Path, fault: str | None, after_restore_file=None) -> str:
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent, prefix="restore-proof-") as tmp:
        if fault:
            raise IsolatedMigrationError("backup_restore_failed", committed=False, durable={"fault": fault})
        restored = Path(tmp) / "restored.db"
        src = None
        dst = None
        try:
            src = _connect_ro(backup)
            dst = sqlite3.connect(restored)
            src.backup(dst)
            dst.commit()
        except OSError as exc:
            raise IsolatedMigrationError("backup_restore_failed", committed=False) from exc
        except sqlite3.Error as exc:
            message = str(exc).lower()
            if "disk is full" in message:
                raise IsolatedMigrationError("insufficient_space", committed=False) from exc
            raise IsolatedMigrationError("backup_restore_failed", committed=False) from exc
        finally:
            if src is not None:
                src.close()
            if dst is not None:
                dst.close()
        if after_restore_file is not None:
            after_restore_file(restored)
        _open_ok(restored)
        return content_digest(restored, immutable=True)


def _open_ok(path: Path) -> None:
    try:
        conn = _connect_ro(path)
    except sqlite3.Error as exc:
        raise IsolatedMigrationError("backup_restore_failed", committed=False) from exc
    try:
        quick = conn.execute("PRAGMA quick_check").fetchone()[0]
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    except sqlite3.Error as exc:
        raise IsolatedMigrationError("backup_restore_failed", committed=False) from exc
    finally:
        conn.close()
    if quick != "ok" or integrity != "ok":
        raise IsolatedMigrationError(
            "backup_not_restorable",
            committed=False,
            durable={"quick_check": quick, "integrity": integrity},
        )


def _connect_ro(path: Path, *, immutable: bool = False) -> sqlite3.Connection:
    # immutable stops SQLite from writing a WAL or SHM beside a backup file.
    suffix = "?mode=ro&immutable=1" if immutable else "?mode=ro"
    conn = sqlite3.connect(Path(path).resolve().as_uri() + suffix, uri=True)
    conn.execute("PRAGMA query_only=ON")
    return conn


def _identity_view(path: Path) -> dict:
    ident = file_identity(path)
    return {
        "volume_serial": str(ident["volume_serial"]).upper(),
        "file_index": int(ident["file_index"]),
        "size": int(ident["size"]),
    }


def _same_backup_identity(actual: dict, expected: dict) -> bool:
    wanted = {
        "volume_serial": str(expected["volume_serial"]).upper(),
        "file_index": int(expected["file_index"]),
        "size": int(expected["size"]),
    }
    return all(actual[key] == wanted[key] for key in wanted)
