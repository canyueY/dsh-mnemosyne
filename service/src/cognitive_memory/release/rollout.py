"""Operator-approved rollout and lossless export before a post-write rollback."""
from contextlib import ExitStack, closing
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from cognitive_memory.release import delivery as release

ACTIONS = ("mirror", "canary", "cutover", "export_rollback")


def settings(plan):
    if "rollout" not in plan:
        return None
    rollout = plan["rollout"]
    if (not isinstance(rollout, dict) or set(rollout) != {"canary_grants", "backup_ms", "restore_ms"}
            or not isinstance(rollout["canary_grants"], list)
            or not 1 <= len(rollout["canary_grants"]) <= 20
            or any(not isinstance(grant, str) or not grant for grant in rollout["canary_grants"])
            or any(type(rollout[key]) is not int or rollout[key] <= 0 for key in ("backup_ms", "restore_ms"))):
        raise release.Gate(10, "rollout_scope_and_time_budgets_required")
    return rollout


def writable(pointer, policy, mode):
    return {**pointer, "mode": mode, "canary_grants": policy["canary_grants"] if mode == "canary" else []}


def bindings(plan, source, pointer, work, stage):
    if settings(plan) is None:
        return {}
    result = {}
    for action in ACTIONS:
        binding = release._binding(action, source, pointer, work, stage)
        prior = {"canary": "mirror-check", "cutover": "canary-check", "export_rollback": "export"}.get(action)
        if prior:
            path = work / (prior + ".json")
            if not path.is_file():
                continue
            receipt = release._read(path)
            if receipt.get("phase") != ("sealed" if prior == "export" else "checked"):
                continue
            binding["prior_receipt_sha256"] = release._digest(receipt)
        result[action + "_binding"] = binding
    return result


def pending(work):
    for action in ("promote", "rollback", *ACTIONS[1:]):
        journal = work / (action + ".json")
        if journal.is_file() and release._read(journal)["phase"] == "intent":
            raise release.Gate(60, "reconcile_required_before_retry")


def confirm_baseline(source, work, stage):
    if release._files(work / "backup") != stage["backup"]:
        raise release.Gate(30, "backup_hash_mismatch")
    files = _attachments(source)
    if release.inspect_bank(source) != stage["source"] or files != stage["source_files"]:
        raise release.Gate(70, "baseline_changed_explicit_reconciliation_required")


def _attachments(root):
    return {key: value for key, value in release._files(root).items() if key != "data/memory.db"}


def _candidate_matches(candidate, stage):
    return (release.inspect_bank(candidate) == stage["candidate"]
            and release._files(candidate) == stage["candidate_files"])


def _export_matches(work, export):
    package = work / export["package"]
    if release._files(package) != export["files"] or release.inspect_bank(package) != export["candidate"]:
        raise release.Gate(30, "compensation_package_changed")
    return package


def record_check(plan, staged, tier, report):
    source, owner, pointer, work, stage = release._staged(plan, staged)
    policy = settings(plan)
    if policy is None or tier not in ("mirror", "canary"):
        raise release.Gate(10, "invalid_rollout_check")
    candidate = work / "candidate"
    promoted = release._promoted(work, stage)
    with release._control(owner), release._fence(source), release._fence(candidate):
        pending(work)
        journal = work / (tier + ".json")
        if not journal.is_file() or release._read(journal)["phase"] != "committed":
            raise release.Gate(60, "rollout_tier_not_active")
        active = release._read(pointer)
        if tier == "mirror":
            passed = (
                active == stage["pointer_before"] and _candidate_matches(candidate, stage)
                and type(report.get("queries")) is int and report["queries"] > 0
                and report.get("matches") == report["queries"] and report.get("write_denied") is True
            )
            summary = {key: report.get(key) for key in ("queries", "matches", "write_denied")}
        else:
            from cognitive_memory.events.contract import PEER_EVENT_TYPE

            with closing(release._ro(release._db(candidate))) as conn:
                event = conn.execute("SELECT event_id FROM events WHERE event_id=? AND event_type=?",
                                     (report.get("event_id"), PEER_EVENT_TYPE)).fetchone()
            passed = (
                active == writable(promoted, policy, "canary") and event is not None
                and report.get("second_writer_refused") is True
                and type(report.get("denied")) is int and report["denied"] > 0
            )
            summary = {key: report.get(key) for key in ("event_id", "denied", "second_writer_refused")}
        if not passed:
            raise release.Gate(30, "rollout_check_not_passed")
        doc = {"phase": "checked", "tier": tier, "checks": summary, "candidate": release.inspect_bank(candidate),
               "candidate_attachments": _attachments(candidate)}
        release._atomic(work / (tier + "-check.json"), doc)
        return doc


def export(plan, staged):
    source, owner, pointer, work, stage = release._staged(plan, staged)
    policy = settings(plan)
    if policy is None:
        raise release.Gate(10, "rollout_not_configured")
    candidate = work / "candidate"
    promoted = release._promoted(work, stage)
    with release._control(owner), ExitStack() as locks:
        pending(work)
        active = release._read(pointer)
        if active not in (writable(promoted, policy, "canary"), writable(promoted, policy, "writable")):
            raise release.Gate(60, "active_writer_required")
        for bank in (source, candidate):
            locks.enter_context(release._fence(bank))
        confirm_baseline(source, work, stage)
        started = perf_counter()
        package = work / ("post-write-" + uuid4().hex)
        release._snapshot(candidate, package)
        candidate_state = release.inspect_bank(package)
        files = release._files(package)
        sidecars = {k: v for k, v in files.items() if k != "data/memory.db"}
        if sidecars != _attachments(candidate):
            raise release.Gate(30, "compensation_attachment_mismatch")
        receipt = {
            "format": "wp11.compensation.v1", "phase": "sealed", "package": package.name,
            "active": active, "source": stage["source"], "candidate": candidate_state, "files": files,
            "candidate_attachments": sidecars, "stage_sha256": release._digest(stage),
            "sealed_at": datetime.now(timezone.utc).isoformat(),
            "elapsed_ms": round((perf_counter() - started) * 1000, 3),
            "replay": "review_required", "auto_replay": False,
        }
        release._atomic(work / (package.name + ".json"), receipt)
        release._atomic(work / "export.json", receipt)
        return receipt


def advance(plan, staged, operation, approval, keyfile):
    if operation not in ACTIONS:
        raise release.Gate(10, "unknown_rollout_operation")
    source, owner, pointer, work, stage = release._staged(plan, staged)
    policy = settings(plan)
    if policy is None:
        raise release.Gate(10, "rollout_not_configured")
    if any(release._compat(plan)[key]["status"] != "supported"
           for key in ("new_reads_old", "old_client_new_server")):
        raise release.Gate(10, "forward_compatibility_unverified")
    promoted = release._promoted(work, stage)
    baseline = stage["pointer_before"]
    canary = writable(promoted, policy, "canary")
    candidate = work / "candidate"
    journal = work / (operation + ".json")
    with release._control(owner), ExitStack() as locks:
        pending(work)
        binding = bindings(plan, source, pointer, work, stage).get(operation + "_binding")
        if binding is None:
            raise release.Gate(60, "previous_rollout_tier_required")
        approval_ref = release._approve(approval, keyfile, binding)
        active = release._read(pointer)
        if journal.is_file() and release._read(journal)["phase"] != "not_committed":
            raise release.Gate(60, "rollout_step_already_recorded")
        for bank in (source, candidate):
            locks.enter_context(release._fence(bank))
        confirm_baseline(source, work, stage)
        if (work / "export_rollback.json").is_file() and operation != "export_rollback":
            raise release.Gate(60, "rolled_back_stage_requires_new_stage")
        if operation in ("mirror", "canary"):
            if active != baseline or not _candidate_matches(candidate, stage):
                raise release.Gate(60, "staged_snapshot_changed")
            if operation == "mirror":
                release._atomic(work / "mirror-pointer.json", {
                    **promoted, "mode": "mirror", "control_pointer": str(pointer),
                })
                receipt = {"phase": "committed", "active": active, "approval_ref": approval_ref,
                           "mirror_pointer": str(work / "mirror-pointer.json")}
                release._atomic(journal, receipt)
                return receipt
            from cognitive_memory.identity.grants import read_grant_on_connection

            with closing(release._ro(release._db(candidate))) as conn:
                conn.row_factory = release.sqlite3.Row
                for ref in policy["canary_grants"]:
                    grant = read_grant_on_connection(conn, ref)
                    if not grant or not grant.is_active() or "memory.write" not in grant.permissions:
                        raise release.Gate(20, "canary_grant_ineligible")
            destination = canary
        elif operation == "cutover":
            canary_check = release._read(work / "canary-check.json")
            observed = release.inspect_bank(candidate)
            if (active != canary or observed["schema"] != plan["target_schema"]
                    or observed != canary_check["candidate"]
                    or _attachments(candidate) != canary_check["candidate_attachments"]):
                raise release.Gate(60, "canary_not_active_or_schema_changed")
            destination = writable(promoted, policy, "writable")
        else:
            exported = release._read(work / "export.json")
            _export_matches(work, exported)
            attachments = _attachments(candidate)
            if (active != exported["active"] or release.inspect_bank(candidate) != exported["candidate"]
                    or attachments != exported["candidate_attachments"]):
                raise release.Gate(70, "candidate_changed_after_export")
            destination = baseline
        event = {"action": operation, "before": active, "after": destination, "approval_ref": approval_ref,
                 "binding": binding}
        return release._commit_pointer(pointer, destination, journal, event)
