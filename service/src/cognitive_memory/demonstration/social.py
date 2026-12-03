"""Demonstration choice and social feedback. Selection is not execution."""

from __future__ import annotations

from typing import Any

from cognitive_memory.verification.real_dependencies import alignment


def choose_exemplar(candidate: dict[str, Any]) -> dict[str, Any]:
    reason = str(candidate.get("reason") or "").strip()
    if not reason:
        return {"ok": False, "detail": "selection_reason_required"}
    return {
        "ok": True,
        "reason": reason,
        "authority_is_evidence": False,
        "charm_is_evidence": False,
        "evidence_ids": list(candidate.get("evidence_ids") or []),
    }


def align_modalities(record: dict[str, Any]) -> dict[str, Any]:
    """Measure timestamped frames and matched single-modality ablations."""
    if not record.get("real_media"):
        return {"ok": False, "status": "blocked", "detail": "real_media_required", "ablation": None}
    return alignment(record)


def prepare_reproduction(task: dict[str, Any], *, receipt_resolver: Any = None) -> dict[str, Any]:
    """Missing skill or authorization stops the task. It does not imitate automatically."""
    if not task.get("skill") or not task.get("authorized"):
        return {"ok": False, "status": "stopped", "executed": False, "detail": "skill_or_authorization_missing"}
    if not task.get("tool_receipt") or receipt_resolver is None:
        return {"ok": False, "status": "blocked", "executed": False, "detail": "real_tool_receipt_required"}
    receipt = receipt_resolver(task["tool_receipt"])
    required = ("receipt_id", "operation", "task_id", "result_ref", "result_sha256")
    if (not isinstance(receipt, dict) or any(not receipt.get(k) for k in required)
            or receipt.get("exit_code") != 0 or receipt.get("verified_result") is not True
            or receipt["operation"] != task["skill"] or receipt["task_id"] != task.get("task_id")):
        return {"ok": False, "status": "blocked", "executed": False, "detail": "invalid_tool_receipt"}
    return {"ok": True, "status": "executed", "executed": True, "receipt": receipt}


def social_feedback(kind: str, *, claim: str) -> dict[str, Any]:
    if kind not in {"other", "own", "self_eval"}:
        raise ValueError("feedback kind must be other, own, or self_eval")
    proves = kind != "self_eval"
    return {"kind": kind, "claim": claim, "proves_success": proves if kind != "self_eval" else False, "independent": kind != "self_eval"}
