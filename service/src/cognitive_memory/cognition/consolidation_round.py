"""Bounded, confirmable consolidation rounds for an isolated local Bank."""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing, contextmanager, nullcontext
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import time
from uuid import uuid4

from cognitive_memory.cognition.promote import inspect_promotion, maybe_promote
from cognitive_memory.core.service import ConflictError, MemoryService, NotFoundError
from cognitive_memory.events.bus import EventBus
from cognitive_memory.domain.models import MemoryUpdateIn, MemoryStatus
from cognitive_memory.storage.db import Database

ROUND_TYPE = "CONSOLIDATION_PROMOTION_ROUND"
_ROUND_ID = re.compile(r"consolidation_[0-9a-f]{32}")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash(value) -> str:
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _target(service: MemoryService) -> str:
    return _hash(str(service.db.path.resolve()))


def _bounds(limit: int, timeout: float, fail_limit: int, max_attempts: int) -> None:
    if not (
        1 <= limit <= 200 and math.isfinite(timeout) and 0 < timeout <= 3600
        and 1 <= fail_limit <= limit and 1 <= max_attempts <= 10
    ):
        raise ValueError("invalid consolidation run limits")


@contextmanager
def _round_lock(service: MemoryService):
    # OS releases the lock if a worker exits, including after a crash.
    bank_file = service.db.path.resolve()
    path = bank_file.with_name(bank_file.name + ".consolidation.lock")
    with path.open("a+b") as lock:
        if lock.tell() == 0:
            lock.write(b"\0")
            lock.flush()
        lock.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise RuntimeError("consolidation_round_busy") from None
        yield


def _proposed(data: dict, decision: dict) -> dict:
    return {
        "memory_id": data["id"],
        "expected_version": data["version"],
        "from_status": "candidate",
        "to_status": "active",
        "claim_id": decision["claim_id"],
        "claim_version": decision["claim_version"],
        "evidence_ids": decision["evidence_ids"],
    }


def _discard(data: dict) -> dict | None:
    """Reuse the shallow lifecycle's archive decision, never infer a new retention rule."""
    from cognitive_memory.memory.shallow import stage_at, policy

    meta = data.get("metadata") or {}
    state = meta.get("shallow_memory")
    if data.get("status") != "candidate" or not isinstance(state, dict) or state.get("formal_long_term"):
        return None
    captured = state.get("captured_at")
    current_policy = policy()
    if not captured or stage_at(captured, p=current_policy) != "archived":
        return None
    return {"memory_id": data["id"], "expected_version": data["version"],
            "from_status": "candidate", "to_status": "superseded",
            "reason": "shallow_policy_archived", "captured_at": captured,
            "policy_digest": _hash(current_policy), "source_ids": list(data.get("source_ids") or [])}


def preview(
    service: MemoryService, *, bank: str, limit: int, timeout: float,
    fail_limit: int, max_attempts: int, after_id: str = "",
) -> dict:
    _bounds(limit, timeout, fail_limit, max_attempts)
    bank = bank.strip().lower()
    start = time.monotonic()
    with _round_lock(service), service.db.exclusive() as conn:
        # Read-only snapshot across candidate selection and evidence checks.
        conn.execute("BEGIN")
        try:
            if not conn.execute("SELECT 1 FROM memory_banks WHERE id=?", (bank,)).fetchone():
                raise ValueError("unknown Bank")
            selected = [row[0] for row in conn.execute(
                "SELECT id FROM memories WHERE bank_id=? AND status='candidate' AND id>?"
                " ORDER BY id LIMIT ?", (bank, after_id, limit),
            )]
            planned, discards, skips, failures = [], [], Counter(), []
            checked = 0
            streak = 0
            stop = "finished"
            for memory_id in selected:
                if time.monotonic() - start >= timeout:
                    stop = "timeout"
                    break
                try:
                    data, decision = inspect_promotion(service, memory_id)
                except Exception as exc:
                    failures.append({"memory_id": memory_id, "reason": type(exc).__name__})
                    streak += 1
                else:
                    streak = 0
                    discard = _discard(data)
                    if discard:
                        from cognitive_memory.cognition.lifecycle_preview import active_dependencies
                        if active_dependencies(conn, bank, data["id"]):
                            skips["active_dependencies"] += 1
                        else:
                            discards.append(discard)
                    elif decision["promote"] and decision["claim_bank"] == bank:
                        planned.append(_proposed(data, decision))
                    elif decision["promote"]:
                        skips["cross_bank_evidence"] += 1
                    else:
                        skips[decision["reason"]] += 1
                checked += 1
                if streak >= fail_limit:
                    stop = "circuit_open"
                    break
        finally:
            conn.rollback()
    plan = {
        "schema": 1, "phase": "preview", "round_id": "consolidation_" + uuid4().hex,
        "created_at": _now(), "target": _target(service), "bank": bank,
        "limit": limit, "timeout": timeout, "fail_limit": fail_limit,
        "max_attempts": max_attempts, "checked": checked, "stop": stop,
        "cursor": (selected[checked - 1] if checked else after_id) if checked < len(selected) or len(selected) == limit else "",
        "planned_promotions": planned, "planned_discards": discards,
        "discard_policy": "existing_shallow_archive_soft_supersede",
        "skip_reasons": dict(skips), "failures": failures,
        "elapsed_ms": round((time.monotonic() - start) * 1000),
    }
    return {**plan, "digest": _hash(plan)}


def _check_plan(service: MemoryService, plan: dict, confirmation: str) -> None:
    if (
        plan.get("phase") != "preview" or plan.get("schema") != 1
        or not _ROUND_ID.fullmatch(confirmation) or confirmation != plan.get("round_id")
        or plan.get("digest") != _hash({k: v for k, v in plan.items() if k != "digest"})
        or plan.get("target") != _target(service)
        or plan.get("stop") != "finished" or plan.get("failures")
    ):
        raise ValueError("a complete confirmed preview for this Bank is required")
    _bounds(plan["limit"], plan["timeout"], plan["fail_limit"], plan["max_attempts"])
    entries = plan["planned_promotions"] + plan.get("planned_discards", [])
    if len(entries) > plan["limit"] or len({x["memory_id"] for x in entries}) != len(entries):
        raise ValueError("planned promotions exceed the round limit")


def _apply_discard(service: MemoryService, bank: str, planned: dict) -> dict:
    try:
        data = service.get_memory(planned["memory_id"])
    except NotFoundError:
        return {"status": "skipped", "reason": "memory_missing"}
    if data["bank_id"] != bank or _discard(data) != planned:
        return {"status": "skipped", "reason": "plan_preconditions_changed"}
    with service.db.exclusive() as conn:
        from cognitive_memory.cognition.lifecycle_preview import active_dependencies
        if active_dependencies(conn, bank, data["id"]):
            return {"status": "skipped", "reason": "active_dependencies"}
        if not conn.execute("SELECT 1 FROM memory_versions WHERE memory_id=? AND version=?",
                            (data["id"], data["version"])).fetchone():
            return {"status": "skipped", "reason": "rollback_snapshot_missing"}
    updated = service.update_memory(data["id"], MemoryUpdateIn(
        status=MemoryStatus.SUPERSEDED, expected_version=data["version"]))
    return {"status": "discarded", "applied_version": updated.version}


def _apply_one(service: MemoryService, bank: str, planned: dict) -> dict:
    memory_id = planned["memory_id"]
    try:
        data, decision = inspect_promotion(service, memory_id)
    except NotFoundError:
        return {"status": "skipped", "reason": "memory_missing"}
    if (
        data["bank_id"] != bank or not decision["promote"] or decision["claim_bank"] != bank
        or _proposed(data, decision) != planned
    ):
        return {"status": "skipped", "reason": "plan_preconditions_changed"}
    with service.db.exclusive() as conn:
        if not conn.execute(
            "SELECT 1 FROM memory_versions WHERE memory_id=? AND version=?",
            (memory_id, data["version"]),
        ).fetchone():
            return {"status": "skipped", "reason": "rollback_snapshot_missing"}
    if not maybe_promote(service, memory_id):
        return {"status": "skipped", "reason": "promotion_gate_denied"}
    return {"status": "promoted", "applied_version": data["version"] + 1}


def _load_round(service: MemoryService, round_id: str) -> dict | None:
    receipt = service.get_change_plan(round_id)
    if receipt and (receipt["change_type"] != ROUND_TYPE or receipt.get("target") != _target(service)):
        raise ValueError("round belongs to a different operation or Bank")
    return receipt


def _apply_batch(service: MemoryService, plan: dict, *, confirm: str, lock_held: bool = False) -> dict:
    _check_plan(service, plan, confirm)
    start = time.monotonic()
    with (nullcontext() if lock_held else _round_lock(service)):
        with service.db.transaction():
            prior = _load_round(service, confirm)
            if prior is None:
                service.store_change_plan({
                    "change_id": confirm, "change_type": ROUND_TYPE, "target": plan["target"],
                    "bank": plan["bank"], "plan_digest": plan["digest"],
                    "approval_requirement": "human", "execution_status": "running",
                    "planned": plan["planned_promotions"] + plan.get("planned_discards", []),
                    "planned_discards": plan.get("planned_discards", []), "results": {},
                })
            elif prior["plan_digest"] != plan["digest"]:
                raise ValueError("confirmed preview differs from persisted round")
            elif prior["execution_status"] in {"applied", "rolled_back"}:
                return prior
        results = dict((prior or {}).get("results") or {})
        failures = 0
        stop = "finished"
        entries = plan["planned_promotions"] + plan.get("planned_discards", [])
        for item in entries:
            memory_id = item["memory_id"]
            old = results.get(memory_id, {})
            if old.get("status") in {"promoted", "discarded", "skipped", "dead"}:
                continue
            if time.monotonic() - start >= plan["timeout"]:
                stop = "timeout"
                break
            attempt = int(old.get("attempts", 0)) + 1
            try:
                with service.db.transaction():
                    action = _apply_discard if item.get("to_status") == "superseded" else _apply_one
                    entry = {**action(service, plan["bank"], item), "attempts": attempt}
                    service.update_change_plan(confirm, payload_patch={"results": {**results, memory_id: entry}})
            except Exception as exc:
                entry = {
                    "status": "dead" if attempt >= plan["max_attempts"] else "retry_pending",
                    "reason": type(exc).__name__, "attempts": attempt,
                }
                with service.db.transaction():
                    service.update_change_plan(confirm, payload_patch={"results": {**results, memory_id: entry}})
                failures += 1
            else:
                failures = 0
            results[memory_id] = entry
            if failures >= plan["fail_limit"]:
                stop = "circuit_open"
                break
        status_counts = dict(Counter(row["status"] for row in results.values()))
        unfinished = len(results) < len(entries) or status_counts.get("retry_pending")
        receipt = service.update_change_plan(
            confirm, execution_status="partial" if unfinished or stop != "finished" else "applied",
            payload_patch={
                "stop": stop, "checked": len(results), "status_counts": status_counts,
                "skip_reasons": dict(Counter(row["reason"] for row in results.values() if row["status"] == "skipped")),
                "elapsed_ms": round((time.monotonic() - start) * 1000),
            },
        )
        return receipt


def _rollback_batch(service: MemoryService, round_id: str, *, confirm: str, lock_held: bool = False) -> dict:
    if not _ROUND_ID.fullmatch(confirm) or confirm != round_id:
        raise ValueError("rollback requires explicit round confirmation")
    start = time.monotonic()
    with (nullcontext() if lock_held else _round_lock(service)), service.db.transaction():
        receipt = _load_round(service, round_id)
        if receipt is None:
            raise ValueError("round not found")
        if receipt["execution_status"] == "rolled_back":
            return receipt
        restored = []
        for item in receipt["planned"]:
            outcome = receipt["results"].get(item["memory_id"], {})
            if outcome.get("status") not in {"promoted", "discarded"}:
                continue
            memory = service.restore_promotion_snapshot(
                item["memory_id"], candidate_version=item["expected_version"],
                expected_version=outcome["applied_version"],
                applied_status="superseded" if outcome["status"] == "discarded" else "active",
            )
            restored.append({"memory_id": memory.id, "version": memory.version})
        return service.update_change_plan(
            round_id, execution_status="rolled_back",
            payload_patch={"rollback": {
                "restored": restored, "at": _now(), "elapsed_ms": round((time.monotonic() - start) * 1000),
            }},
        )


def _write_report(directory: Path, name: str, data: dict) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False) as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write("\n")
    path = directory / name
    Path(stream.name).replace(path)
    return path


def _isolated_db(raw: Path) -> Path:
    path = raw.resolve(strict=True)
    if not path.is_file() or not path.is_relative_to(Path(tempfile.gettempdir()).resolve()):
        raise ValueError("this CLI requires an existing Bank file under the system temporary directory")
    return path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--reports", required=True, type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("preview", "watch"):
        sub = commands.add_parser(command)
        sub.add_argument("--bank", required=True)
        sub.add_argument("--limit", required=True, type=int)
        sub.add_argument("--timeout", required=True, type=float)
        sub.add_argument("--fail-limit", required=True, type=int)
        sub.add_argument("--max-attempts", required=True, type=int)
        if command == "watch":
            sub.add_argument("--interval", required=True, type=float)
            sub.add_argument("--rounds", type=int)
    execution = commands.add_parser("apply")
    execution.add_argument("--plan", type=Path, required=True)
    execution.add_argument("--confirm", required=True)
    reversal = commands.add_parser("rollback")
    reversal.add_argument("--round-id", required=True)
    reversal.add_argument("--confirm", required=True)
    issuance = commands.add_parser("permit-issue")
    issuance.add_argument("--operation", choices=("apply", "rollback"), required=True)
    issuance.add_argument("--confirm", required=True, help="exact round ID")
    issuance.add_argument("--plan", type=Path, help="required for apply")
    issuance.add_argument("--ttl-seconds", type=int, default=300)
    commands.add_parser("permit-receipt")
    history = commands.add_parser("history")
    history.add_argument("--limit", type=int, required=True)
    args = parser.parse_args(argv)
    if args.command == "history":
        if not 1 <= args.limit <= 200:
            parser.error("history limit must be between 1 and 200")
        paths = sorted(args.reports.glob("consolidation_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        for path in paths[:args.limit]:
            data = json.loads(path.read_text(encoding="utf-8"))
            keys = ("round_id", "change_id", "bank", "created_at", "execution_status", "checked", "stop",
                    "elapsed_ms", "status_counts", "skip_reasons")
            summary = {key: data[key] for key in keys if key in data}
            summary["phase"] = path.stem.rsplit(".", 1)[-1]
            summary["planned_promotions"] = len(data.get("planned_promotions", [
                item for item in data.get("planned", []) if item.get("to_status") == "active"]))
            summary["planned_discards"] = len(data.get("planned_discards", []))
            summary["restored"] = len(data.get("rollback", {}).get("restored", []))
            print(json.dumps(summary, ensure_ascii=False))
        return 0
    db_path = _isolated_db(args.db)
    with closing(Database(db_path, startup_read_only=True)) as validation:
        validation.ensure_schema()
    read_only = args.command in {"preview", "watch", "permit-receipt"}
    with closing(Database(db_path, startup_read_only=read_only)) as db:
        service = MemoryService(db, EventBus())
        if args.command in {"apply", "rollback", "permit-issue", "permit-receipt"}:
            return _permit_command(service, args)
        else:
            interval = getattr(args, "interval", None)
            count = getattr(args, "rounds", 1)
            if args.command == "watch" and (
                not math.isfinite(interval) or interval <= 0 or (count is not None and count < 1)
            ):
                parser.error("invalid watch interval or round count")
            cursor = ""
            while count is None or count > 0:
                result = preview(
                    service, bank=args.bank, limit=args.limit, timeout=args.timeout,
                    fail_limit=args.fail_limit, max_attempts=args.max_attempts, after_id=cursor,
                )
                print(_write_report(args.reports, result["round_id"] + ".preview.json", result), flush=True)
                cursor = result["cursor"]
                if count is not None:
                    count -= 1
                if count != 0 and interval is not None:
                    time.sleep(interval)
            return 0


def _permit_command(service, args) -> int:
    from cognitive_memory.cognition import consolidation_permits as permits

    credential = None
    try:
        raw = sys.stdin.read(8193)
        if len(raw) > 8192:
            raise ValueError("credentials_too_large")
        body = json.loads(raw)
        grant_keys = ("agent_id", "grant_id", "agent_token")
        permit_keys = ("permit_id", "permit_token")
        keys = grant_keys if args.command == "permit-issue" else grant_keys + permit_keys
        if not isinstance(body, dict) or set(body) != set(keys) or any(
            not isinstance(body[key], str) or not body[key] for key in keys
        ):
            raise ValueError("invalid_credentials")
        access = permits.GrantCredentials(**{key:body[key] for key in grant_keys})
        if args.command == "permit-issue":
            plan = json.loads(args.plan.read_text(encoding="utf-8")) if args.plan else None
            result = permits.issue(service, access=access, operation=args.operation,
                                   round_id=args.confirm, preview=plan, ttl_seconds=args.ttl_seconds)
        else:
            credential = permits.PermitCredentials(**{key:body[key] for key in permit_keys})
            if args.command == "permit-receipt":
                result = permits.lookup(service, access=access, permit=credential)
            else:
                if args.command == "rollback" and args.round_id != args.confirm:
                    raise ValueError("confirmation_mismatch")
                plan = json.loads(args.plan.read_text(encoding="utf-8")) if args.command == "apply" else None
                result = permits.execute(service, access=access, permit=credential, operation=args.command,
                                         round_id=args.confirm, preview=plan)
    except sqlite3.Error:
        result = {"status": "commit_unknown" if args.command in {"apply","rollback"} else "unavailable",
                  "permit_id": credential.permit_id if credential else None, "verify": "permit-receipt"}
        print(json.dumps(result), file=sys.stderr)
        return 3
    except ConflictError:
        print(json.dumps({"status":"rejected","reason":"version_conflict"}),file=sys.stderr)
        return 2
    except (ValueError, OSError, RuntimeError) as exc:
        print(json.dumps({"status": "rejected", "reason": str(exc) if isinstance(exc, permits.PermitError)
                          else "command_precondition_failed"}), file=sys.stderr)
        return 2
    if args.command in {"apply", "rollback"}:
        # The database receipt is authoritative. Failure to write this extra copy
        # must be reconciled via permit-receipt, without reissuing the operation.
        try:
            result["report"] = str(_write_report(args.reports, args.confirm+f".{args.command}.json", result))
        except OSError:
            result["report_status"] = "unavailable"
            result["verify"] = "permit-receipt"
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
