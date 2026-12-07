"""WP11 release staging and controlled switch of a managed Bank pointer."""
from contextlib import ExitStack, closing, contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import hmac
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
from uuid import uuid4
from time import perf_counter

from cognitive_memory.onboarding import node_running
from cognitive_memory.release.commands import _sha

DIRECTIONS = ("new_reads_old", "old_reads_new", "old_client_new_server", "new_client_old_server")
RUNTIME = {"runtime", "logs", "cache", "backups", "migration-backups", ".wp11-lock"}


class Gate(ValueError):
    def __init__(self, code, reason):
        self.code = code
        super().__init__(reason)


def _encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def _digest(value):
    return sha256(_encode(value)).hexdigest()


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _atomic(path, body):
    temp = path.with_name("." + path.name + "." + uuid4().hex)
    with temp.open("xb") as stream:
        stream.write(_encode(body) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)
    if os.name != "nt":
        descriptor = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def _distinct(*paths):
    if any(a == b or a in b.parents or b in a.parents
           for i, a in enumerate(paths) for b in paths[i + 1:]):
        raise Gate(40, "overlapping_release_paths")


def _tree(root):
    for current, dirs, names in os.walk(root):
        base = Path(current)
        children = []
        for name in sorted(dirs + names):
            path = base / name
            info = path.lstat()
            if path.is_symlink() or getattr(info, "st_file_attributes", 0) & 0x400:
                raise Gate(40, "linked_bank_entry")
            relative = path.relative_to(root)
            if any(part in RUNTIME for part in relative.parts):
                continue
            if path.is_dir():
                children.append(name)
            elif stat.S_ISREG(info.st_mode):
                if name not in {"memory.db-wal", "memory.db-shm", "memory.db-journal"}:
                    yield relative
            else:
                raise Gate(40, "nonregular_bank_entry")
        dirs[:] = children


def _files(root):
    return {relative.as_posix(): _sha(root / relative) for relative in _tree(root)}


def _db(root):
    path = root / "data" / "memory.db"
    if not path.is_file() or path.resolve() != path:
        raise Gate(40, "unavailable_bank_database")
    return path


def _ro(path):
    return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)


def inspect_bank(root):
    with closing(_ro(_db(root))) as conn:
        if conn.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or conn.execute("PRAGMA foreign_key_check").fetchone():
            raise Gate(30, "bank_integrity_failed")
        schema = [x[0] for x in conn.execute("SELECT id FROM schema_migrations ORDER BY id")]
        if not schema:
            raise Gate(10, "unrecognized_bank_schema")
        hashes = sha256()
        for line in conn.iterdump():
            hashes.update(line.encode())
            hashes.update(b"\n")
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table, column in (("media_assets", "uri"),):
            if table in tables:
                for (uri,) in conn.execute(f"SELECT {column} FROM {table} WHERE {column}!='' AND deleted_at IS NULL"):
                    if "://" in uri or Path(uri).is_absolute() or ":" in uri:
                        raise Gate(10, "unmapped_external_media_reference")
                    asset = (root / uri).resolve()
                    if root not in asset.parents or not asset.is_file():
                        raise Gate(30, "media_reference_unavailable")
        return {"schema": schema, "logical_sha256": hashes.hexdigest()}


@contextmanager
def _fence(root):
    if node_running(root) or (root / "runtime" / "service.lock").exists():
        raise Gate(40, "writer_not_stopped")
    try:
        with closing(sqlite3.connect(_db(root), timeout=2)) as conn:
            conn.execute("BEGIN IMMEDIATE")
            if node_running(root):
                raise Gate(40, "writer_not_stopped")
            yield
    except sqlite3.OperationalError as exc:
        raise Gate(40, "bank_writer_or_sqlite_unavailable") from exc


def _snapshot(source, dest):
    dest.mkdir(mode=0o700)
    for rel in _tree(source):
        current, output = source / rel, dest / rel
        output.parent.mkdir(parents=True, exist_ok=True)
        if rel.as_posix() == "data/memory.db":
            with closing(_ro(current)) as original, closing(sqlite3.connect(output)) as copy:
                original.backup(copy)
        else:
            shutil.copy2(current, output)
    if inspect_bank(dest) != inspect_bank(source):
        raise Gate(30, "snapshot_logical_mismatch")


def _config(plan):
    source = Path(plan["source"]).resolve(strict=True)
    owner = Path(plan["workspace"]).resolve(strict=True)
    pointer = Path(plan["pointer"]).absolute()
    if pointer != pointer.resolve() or pointer.parent != owner:
        raise Gate(40, "pointer_outside_release_workspace")
    _distinct(source, owner)
    return source, owner, pointer


def _compat(plan):
    matrix = plan["compatibility"]
    if set(matrix) != set(DIRECTIONS) or any(
        not isinstance(value, dict) or value.get("status") not in {"supported", "reject", "adapter_required"}
        or not isinstance(value.get("evidence"), str) or not value["evidence"]
        for value in matrix.values()
    ):
        raise Gate(10, "four_way_compatibility_required")
    return matrix


def preflight(plan):
    source, owner, pointer = _config(plan)
    from cognitive_memory.release.rollout import settings

    settings(plan)
    compat = _compat(plan)
    artifact = Path(plan["wheel"]).resolve(strict=True)
    lock = Path(plan["dependency_lock"]).resolve(strict=True)
    if _sha(artifact) != plan["wheel_sha256"] or _sha(lock) != plan["dependency_lock_sha256"]:
        raise Gate(10, "artifact_or_lock_changed")
    if not re.fullmatch(r"[a-f0-9]{40}", plan.get("git_sha", "")):
        raise Gate(10, "source_identity_missing")
    bank = inspect_bank(source)
    if bank["schema"] != plan["source_schema"]:
        raise Gate(10, "unexpected_source_schema")
    if shutil.disk_usage(owner).free < int(plan["min_free_bytes"]):
        raise Gate(40, "insufficient_capacity")
    if not pointer.is_file():
        raise Gate(40, "managed_pointer_missing")
    existing = _read(pointer)
    if (existing.get("format") != "wp11.pointer.v1" or existing.get("bank_root") != str(source)
            or existing.get("mode") != "read_only" or not Path(existing.get("python", "")).is_file()):
        raise Gate(10, "baseline_pointer_contract")
    if not isinstance(plan.get("api_version"), str) or not plan.get("profile") or not plan.get("schema_sha256"):
        raise Gate(10, "manifest_contract_missing")
    return {"ok": True, "phase": "preflight", "manifest_sha256": _digest(plan), "source": bank,
            "compatibility": compat, "pointer_before": existing}


def build(plan):
    """Build wheel and npm bundle from a clean Git checkout into a new output."""
    repo = Path(plan["checkout"]).resolve(strict=True)
    output = Path(plan["output"]).resolve()
    _distinct(repo, output)
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], text=True, timeout=45).strip()
    if git("status", "--porcelain") or git("rev-parse", "HEAD") != plan["git_sha"]:
        raise Gate(10, "unapproved_or_dirty_source")
    output.mkdir(mode=0o700)
    subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-index", "--no-deps", "--no-build-isolation",
                    "--wheel-dir", str(output), str(repo / "service")], check=True, timeout=180)
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if npm is None:
        raise Gate(40, "npm_unavailable")
    subprocess.run([npm, "--offline", "pack", "--pack-destination", str(output)], cwd=repo, check=True, timeout=180)
    if git("status", "--porcelain") or git("rev-parse", "HEAD") != plan["git_sha"]:
        raise Gate(10, "source_changed_during_build")
    manifest = {"git_sha": plan["git_sha"], "source_tree": git("rev-parse", "HEAD^{tree}"),
                "artifacts": _files(output), "dependency_lock_sha256": _sha(Path(plan["dependency_lock"]))}
    _atomic(output / "build.json", manifest)
    return manifest


def _candidate_python(plan, work):
    import venv
    lock = work / "requirements.lock"
    shutil.copyfile(plan["dependency_lock"], lock)
    if _sha(lock) != plan["dependency_lock_sha256"]:
        raise Gate(10, "dependency_lock_changed")
    env = work / "venv"
    venv.EnvBuilder(with_pip=True).create(env)
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    subprocess.run([str(python), "-Im", "pip", "install", "--no-index", "--require-hashes",
                    "--find-links", str(Path(plan["wheelhouse"]).resolve(strict=True)),
                    "-r", str(lock)], check=True, timeout=240)
    wheel = work / Path(plan["wheel"]).name
    shutil.copyfile(plan["wheel"], wheel)
    if _sha(wheel) != plan["wheel_sha256"]:
        raise Gate(10, "artifact_changed")
    subprocess.run([str(python), "-Im", "pip", "install", "--no-index", "--no-deps", str(wheel)],
                   check=True, timeout=90)
    subprocess.run([str(python), "-Im", "pip", "check"], check=True, timeout=90)
    return python


def stage(plan, *, install=_candidate_python):
    source, owner, _ = _config(plan)
    before = preflight(plan)
    work = Path(tempfile.mkdtemp(prefix="wp11-", dir=owner))
    backup, candidate = work / "backup", work / "candidate"
    backup_started = perf_counter()
    with _fence(source):
        source_files = {name: sha for name, sha in _files(source).items() if name != "data/memory.db"}
        _snapshot(source, backup)
        if {name: sha for name, sha in _files(backup).items() if name != "data/memory.db"} != source_files:
            raise Gate(30, "backup_file_manifest_mismatch")
        if inspect_bank(backup) != before["source"]:
            raise Gate(60, "source_changed_after_preflight")
    sealed = _files(backup)
    backup_ms = (perf_counter() - backup_started) * 1000
    restore_started = perf_counter()
    _snapshot(backup, candidate)
    if _files(backup) != sealed:
        raise Gate(30, "backup_hash_mismatch")
    restored = inspect_bank(candidate)
    if restored != before["source"] or {
        name: sha for name, sha in _files(candidate).items() if name != "data/memory.db"
    } != source_files:
        raise Gate(30, "rehearsal_restore_mismatch")
    restore_ms = (perf_counter() - restore_started) * 1000
    from cognitive_memory.release.rollout import settings

    rollout = settings(plan)
    timings = {"backup_ms": round(backup_ms, 3), "restore_ms": round(restore_ms, 3)}
    if rollout and any(timings[key] > rollout[key] for key in timings):
        raise Gate(30, "stage_recovery_budget_exceeded")
    python = install(plan, work)
    result = _migrate(python, candidate, plan)
    after = inspect_bank(candidate)
    if after["schema"] != plan["target_schema"] or result["schema_sha256"] != plan["schema_sha256"]:
        raise Gate(10, "installed_schema_mismatch")
    doc = {**before, "phase": "staged", "workspace": str(work), "backup": sealed, "candidate": after,
           "candidate_files": _files(candidate), "source_files": source_files, "python": str(python),
           "restored_before_migration": restored, "timing_ms": timings,
           "installed_receipt": result}
    _atomic(work / "stage.json", doc)
    return doc


def _migrate(python, dest, plan):
    caller = ("import json,sys; from pathlib import Path;"
              "from cognitive_memory.release.delivery import installed_verify;"
              "print(json.dumps(installed_verify(Path(sys.argv[1]),json.loads(sys.argv[2]))))")
    return json.loads(subprocess.check_output(
        [str(python), "-Ic", caller, str(dest), json.dumps(plan["target_schema"])],
        text=True, encoding="utf8", timeout=180,
    ))


def installed_verify(dest, expected):
    from cognitive_memory.bootstrap import build_context
    from cognitive_memory.storage.db import Database
    from cognitive_memory.storage.migrations import MIGRATIONS
    from fastapi.testclient import TestClient

    ids = sorted(mid for mid, _ in MIGRATIONS)
    if ids != expected:
        raise Gate(10, "wheel_schema_contract_mismatch")
    with closing(Database(_db(dest))) as db:
        applied = db.ensure_schema()
    ctx = build_context(data_dir=str(dest), token=uuid4().hex, startup_read_only=True)
    try:
        with TestClient(ctx.app) as client:
            response = client.get("/healthz")
            if not response.is_success:
                raise Gate(30, "installed_read_only_host_failed")
    finally:
        ctx.db.close()
    return {"applied": applied, "schema_sha256": _digest(MIGRATIONS), "read_only_host": True}


def _approve(path, keyfile, binding):
    envelope = _read(path)
    grant = envelope["approval"]
    key = Path(keyfile).read_bytes()
    signed = hmac.new(key, _encode(grant), sha256).hexdigest()
    clock = datetime.now(timezone.utc)
    if (len(key) < 32 or not hmac.compare_digest(signed, envelope.get("signature", ""))
            or grant.get("binding") != binding or not grant.get("approval_ref")
            or not datetime.fromisoformat(grant["valid_from"]) <= clock < datetime.fromisoformat(grant["expires_at"])):
        raise Gate(20, "approval_invalid_or_outside_window")
    return grant["approval_ref"]


@contextmanager
def _control(owner):
    lock = owner / ".wp11-lock"
    # A process crash releases this lock without removing the shared inode.
    with lock.open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise Gate(60, "reconcile_locked_release") from exc
        yield


def _staged(plan, staged):
    source, owner, pointer = _config(plan)
    work = Path(staged).resolve(strict=True)
    if work.parent != owner:
        raise Gate(40, "invalid_stage_location")
    receipt = _read(work / "stage.json")
    if receipt["manifest_sha256"] != _digest(plan):
        raise Gate(10, "stage_manifest_changed")
    return source, owner, pointer, work, receipt


def restore(plan, staged, destination):
    """Recover the sealed Bank to a new directory without requiring the original Bank."""
    owner = Path(plan["workspace"]).resolve(strict=True)
    work = Path(staged).resolve(strict=True)
    target = Path(destination).absolute()
    if work.parent != owner or target != target.resolve() or target.exists():
        raise Gate(40, "restore_requires_new_directory")
    _distinct(Path(plan["source"]).resolve(), owner, target)
    backup = work / "backup"
    started = perf_counter()
    with _control(owner):
        receipt = _read(work / "stage.json")
        if receipt["manifest_sha256"] != _digest(plan):
            raise Gate(10, "stage_manifest_changed")
        if _files(backup) != receipt["backup"] or inspect_bank(backup) != receipt["source"]:
            raise Gate(30, "backup_hash_mismatch")
        target.mkdir(mode=0o700)
        for relative in _tree(backup):
            copy = target / relative
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(backup / relative, copy)
        files = _files(target)
        if files != receipt["backup"] or inspect_bank(target) != receipt["source"]:
            raise Gate(30, "restored_bank_hash_mismatch")
        return {"phase": "restored", "root": str(target), "files": files, "source": receipt["source"],
                "elapsed_ms": round((perf_counter() - started) * 1000, 3)}


def _binding(action, source, pointer, work, receipt):
    return {"action": action, "source": str(source), "pointer": str(pointer), "stage": str(work),
            "stage_sha256": _digest(receipt), "release": receipt["manifest_sha256"]}


def status(plan, staged):
    source, _, pointer, work, receipt = _staged(plan, staged)
    from cognitive_memory.release.rollout import ACTIONS, bindings, settings, writable

    policy = settings(plan)
    current = _read(pointer)
    if current == receipt["pointer_before"]:
        state = "baseline"
    elif current == _promoted(work, receipt):
        state = "candidate"
    elif policy and current == writable(_promoted(work, receipt), policy, "canary"):
        state = "canary"
    elif policy and current == writable(_promoted(work, receipt), policy, "writable"):
        state = "writable"
    else:
        state = "unknown"
    steps = {}
    for action in ("promote", "rollback", *ACTIONS[1:]):
        journal = work / (action + ".json")
        if journal.is_file():
            entry = _read(journal)
            steps[action] = ("committed_by_pointer" if current == entry["after"] else
                             "before_or_superseded" if current == entry["before"] else "unknown")
    if (work / "mirror.json").is_file():
        steps["mirror"] = "staged_read_only"
    return {**bindings(plan, source, pointer, work, receipt), "phase": state, "journal": steps, "staged": str(work), "active": current,
            "promote_binding": _binding("promote", source, pointer, work, receipt),
            "rollback_binding": _binding("rollback", source, pointer, work, receipt)}


def reconcile(plan, staged):
    from cognitive_memory.release.rollout import ACTIONS

    _, owner, pointer, work, _ = _staged(plan, staged)
    with _control(owner):
        result = status(plan, staged)
        if result["phase"] == "unknown":
            raise Gate(60, "pointer_changed_reconcile_first")
        current = _read(pointer)
        for action in ("promote", "rollback", *ACTIONS[1:]):
            journal = work / (action + ".json")
            if not journal.is_file():
                continue
            entry = _read(journal)
            if entry["phase"] != "intent":
                continue
            if current == entry["after"]:
                final = "committed"
            elif current == entry["before"]:
                final = "not_committed"
            else:
                raise Gate(60, "cannot_reconcile_pointer")
            _atomic(journal, {**entry, "phase": final, "reconciled": True})
        return status(plan, staged)


def _promoted(work, receipt):
    return {"format": "wp11.pointer.v1", "bank_root": str(work / "candidate"),
            "python": receipt["python"], "mode": "read_only",
            "release": receipt["manifest_sha256"]}


def switch(plan, staged, approval, keyfile, *, rollback=False):
    source, owner, pointer, work, receipt = _staged(plan, staged)
    action = "rollback" if rollback else "promote"
    approval_ref = _approve(approval, keyfile, _binding(action, source, pointer, work, receipt))
    compat = _compat(plan)
    if not rollback and "rollout" in plan:
        raise Gate(60, "phased_rollout_required")
    if not rollback and any(compat[direction]["status"] != "supported"
                            for direction in ("new_reads_old", "old_client_new_server")):
        raise Gate(10, "forward_compatibility_unverified")
    previous, promoted = receipt["pointer_before"], _promoted(work, receipt)
    expected, destination = (promoted, previous) if rollback else (previous, promoted)
    candidate = work / "candidate"
    with _control(owner), ExitStack() as locks:
        active = _read(pointer)
        if rollback and active.get("mode") in ("canary", "writable"):
            raise Gate(70, "active_writer_export_rollback_required")
        for operation in ("promote", "rollback"):
            pending = work / (operation + ".json")
            if pending.is_file() and _read(pending)["phase"] == "intent":
                raise Gate(60, "reconcile_required_before_retry")
        completed_rollback = work / "rollback.json"
        if not rollback and completed_rollback.is_file() and _read(completed_rollback)["phase"] == "committed":
            raise Gate(60, "rolled_back_stage_requires_new_stage")
        if active == destination:
            return {"phase": "already_applied", "active": active}
        if active != expected or previous.get("bank_root") != str(source):
            raise Gate(60, "pointer_changed_reconcile_first")
        locks.enter_context(_fence(source))
        locks.enter_context(_fence(candidate))
        if _files(work / "backup") != receipt["backup"]:
            raise Gate(30, "backup_hash_mismatch")
        if inspect_bank(source) != receipt["source"] or inspect_bank(candidate) != receipt["candidate"]:
            raise Gate(70 if rollback else 60, "bank_changed_explicit_reconciliation_required")
        source_files = {name: sha for name, sha in _files(source).items() if name != "data/memory.db"}
        if source_files != receipt["source_files"] or _files(candidate) != receipt["candidate_files"]:
            raise Gate(70 if rollback else 60, "bank_files_changed_explicit_reconciliation_required")
        event = {"action": action, "approval_ref": approval_ref, "before": active, "after": destination,
                 "stage_sha256": _digest(receipt)}
        journal = work / (action + ".json")
        return _commit_pointer(pointer, destination, journal, event)


def _commit_pointer(pointer, destination, journal, event):
    _atomic(journal, {**event, "phase": "intent"})
    try:
        _atomic(pointer, destination)
        _atomic(journal, {**event, "phase": "committed"})
    except OSError as exc:
        raise Gate(60, "switch_commit_unknown") from exc
    return {"phase": "committed", "active": destination, "action": event["action"]}
