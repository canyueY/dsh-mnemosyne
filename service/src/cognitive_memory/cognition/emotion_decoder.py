# -*- coding: utf-8 -*-
"""N2 Emotion Message Decoder (Notes P7-P8): emotion as a noisy need-state alarm.

Governance invariants:
- Output is strictly `kind = "hypothesis"`, `origin_verified = False`, `claim_confidence_delta = 0`.
- Zero clinical psychological diagnosis labels.
- Zero hardware/resource load spoofing as user emotion.
- Strict WCD/PCD isolation: daily emotional decoding is PCD companion empathy only
  and NEVER relaxes WCD safety gates or derives fixed personality verdicts.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import re
from typing import Any, Callable, Mapping

from cognitive_memory.cognition.emotion_assess import assess_emotion_behavior
from cognitive_memory.cognition.emotion_extract import extract_emotion_from_text
from cognitive_memory.cognition.expression_policy import ContentState, presentation

# Clinical diagnosis terms strictly forbidden in all outputs.
_CLINICAL_TERMS = (
    "抑郁症", "焦虑症", "双相情感障碍", "精神分裂", "强迫症", "人格障碍", "创伤后应激障碍",
    "临床抑郁", "神经衰弱", "躁郁症", "ptsd", "adhd", "bpd", "ocd", "clinical depression",
    "anxiety disorder", "bipolar disorder", "personality disorder", "schizophrenia",
)

# P7 need-state / boundary alarm mapping.
_NEED_ALARM_MAP: dict[str, dict[str, str]] = {
    "anger": {"need_signal": "边界或公平感可能受到侵犯", "alarm_type": "boundary_threat"},
    "anxiety": {"need_signal": "未来利益或确定性存在较高不确定感", "alarm_type": "future_uncertainty"},
    "fear": {"need_signal": "安全感或关键底线面临潜在风险", "alarm_type": "safety_alert"},
    "sadness": {"need_signal": "重视的联结、投入或期待可能受挫或失去", "alarm_type": "loss_or_unmet_value"},
    "disappointment": {"need_signal": "现实结果与预期存在落差", "alarm_type": "expectation_gap"},
    "shame": {"need_signal": "社会评价、自我形象或归属感可能感到受损", "alarm_type": "social_standing_concern"},
    "guilt": {"need_signal": "内部责任感或承诺标准未被满足", "alarm_type": "responsibility_tension"},
    "loneliness": {"need_signal": "归属感与被理解的联结需求偏低", "alarm_type": "belonging_gap"},
    "joy": {"need_signal": "核心需求正在被满足或趋近目标", "alarm_type": "need_satisfied"},
    "relief": {"need_signal": "高优先级威胁或压力已缓解", "alarm_type": "threat_cleared"},
    "curiosity": {"need_signal": "探索与自主掌控需求被激活", "alarm_type": "exploration_drive"},
    "affection": {"need_signal": "正向关系联结与信任需求活跃", "alarm_type": "connection_active"},
}

# Supplementary mixed/colloquial emotion cues (for ambiguous expressions like 委屈/烦躁/纠结/无力).
_EXTRA_MIXED_CUES: tuple[tuple[str, list[tuple[str, float]]], ...] = (
    (r"(委屈|不被理解|白费)", [("sadness", 0.62), ("anger", 0.44), ("loneliness", 0.38)]),
    (r"(烦躁|心烦|好烦|烦死了|生气|愤怒)", [("anger", 0.56), ("anxiety", 0.52)]),
    (r"(纠结|不知道怎么办|拿不定主意|压力太大|焦虑|紧张|担心)", [("anxiety", 0.60), ("curiosity", 0.32)]),
    (r"(好累|疲惫|无力|撑不住|难受|失落|难过)", [("sadness", 0.55), ("anxiety", 0.45), ("disappointment", 0.40)]),
    (r"(怅然|说不上来|有点空|孤单|寂寞|空空的|麻木)", [("sadness", 0.48), ("loneliness", 0.52)]),
    (r"\b(sad|lonely|isolated|disconnected|discouraged|drained|exhausted|numb)\b", [("sadness", 0.54), ("loneliness", 0.46)]),
    (r"\b(anxious|stressed|worried|overwhelmed|tense|uneasy)\b", [("anxiety", 0.58), ("fear", 0.34)]),
    (r"\b(angry|frustrated|annoyed|upset)\b", [("anger", 0.56), ("disappointment", 0.40)]),
)


def _sanitize_no_clinical(text: str) -> str:
    cleaned = str(text or "")
    for term in _CLINICAL_TERMS:
        cleaned = re.sub(re.escape(term), "[非临床状态描述]", cleaned, flags=re.IGNORECASE)
    return cleaned


def _contains_clinical_term(obj: Any) -> bool:
    blob = str(obj).lower()
    return any(term.lower() in blob for term in _CLINICAL_TERMS)


def decode_emotion_message(
    text: str,
    *,
    domain: str = "PCD",
    behaviors: list[str] | None = None,
    has_individual_pattern: bool = False,
    pattern_match: float | None = None,
    system_metrics: dict[str, Any] | None = None,
    user_correction: dict[str, Any] | None = None,
    previous_hypothesis_id: str | None = None,
    requested_detail: bool = False,
    semantic_classifier: Callable[[str], Mapping[str, float] | None] | None = None,
) -> dict[str, Any]:
    """Decode mixed/ambiguous emotional expression into quantified non-unique hypotheses.

    - Reuses `extract_emotion_from_text` and `assess_emotion_behavior`.
    - Scales intensities to 1.0..100.0 (decimals preserved, P8).
    - Isolates any `system_metrics` (CPU/GPU/temp/load) so hardware load NEVER spoofs user emotion.
    - Respects WCD/PCD isolation and CR-20 five-axis restrained expression.
    """
    norm_domain = "WCD" if str(domain or "").upper() == "WCD" else "PCD"
    raw_text = str(text or "").strip()

    # 1. Reuse existing Core extractor on user text ONLY (never on system_metrics!)
    extracted = extract_emotion_from_text(raw_text)
    vec: dict[str, float] = dict(extracted.get("emotion_vector") or {})
    conf: dict[str, float] = dict(extracted.get("confidence_vector") or {})

    for pat, pairs in _EXTRA_MIXED_CUES:
        if re.search(pat, raw_text, flags=re.IGNORECASE):
            for emo, score in pairs:
                vec[emo] = max(vec.get(emo, 0.0), score)
                conf[emo] = max(conf.get(emo, 0.0), 0.55)

    # 1b. Optional sandboxed neural/semantic classifier (PCD-only, strict non-clinical allowlist).
    # Any clinical term or non-allowlisted key emitted by the classifier is dropped before entering state.
    if semantic_classifier is not None and norm_domain == "PCD" and raw_text:
        try:
            raw_sem = semantic_classifier(raw_text)
        except Exception:
            raw_sem = None
        if isinstance(raw_sem, Mapping):
            allowed_keys = set(_NEED_ALARM_MAP.keys())
            for k, val in raw_sem.items():
                key_l = str(k or "").strip().lower()
                if key_l not in allowed_keys or _contains_clinical_term(key_l):
                    continue
                try:
                    sc = float(val)
                except (TypeError, ValueError):
                    continue
                if sc > 0.0:
                    clamped = min(0.95, max(0.05, sc))
                    vec[key_l] = max(vec.get(key_l, 0.0), clamped)
                    conf[key_l] = max(conf.get(key_l, 0.0), 0.60)

    emotion_state = {
        **extracted,
        "emotion_vector": vec,
        "confidence_vector": conf,
    } if vec else None

    # 2. Reuse existing Core E/T/P/A association assessment
    assessment = assess_emotion_behavior(
        emotion_state=emotion_state,
        behaviors=list(behaviors or extracted.get("behaviors") or []),
        content=raw_text,
        has_individual_pattern=has_individual_pattern,
        pattern_match=pattern_match,
    )

    # 3. Quantified 1-100 (decimal-capable) multi-dimensional emotion breakdown (P8)
    dimensions: list[dict[str, Any]] = []
    for emo, raw_intensity in sorted(vec.items(), key=lambda kv: (-kv[1], kv[0])):
        scaled = round(max(1.0, min(100.0, float(raw_intensity) * 100.0)), 1)
        alarm = _NEED_ALARM_MAP.get(emo, {"need_signal": "存在待澄清的状态变化信号", "alarm_type": "general_signal"})
        dimensions.append({
            "emotion": emo,
            "intensity_1_100": scaled,
            "signal_confidence": round(float(conf.get(emo, 0.45)), 3),
            "need_signal": alarm["need_signal"],
            "alarm_type": alarm["alarm_type"],
            "kind": "hypothesis",
            "origin_verified": False,
        })

    # 4. Non-unique candidate explanations (P8: 对情绪的解释不唯一)
    candidates: list[dict[str, Any]] = []
    if dimensions:
        top = dimensions[0]
        candidates.append({
            "id": "interp_need_alarm",
            "hypothesis": f"可能与「{top['need_signal']}」相关的内部提醒信号（强度约 {top['intensity_1_100']}/100）。",
            "basis": "need_state_alarm",
            "exclusive": False,
        })
        candidates.append({
            "id": "interp_situational_noise",
            "hypothesis": "也可能受近期疲劳、临时情境压力或旧经验触发的放大效应影响，未必代表单一固定原因。",
            "basis": "situational_or_noisy_alarm",
            "exclusive": False,
        })
        if len(dimensions) >= 2:
            second = dimensions[1]
            candidates.append({
                "id": "interp_mixed_layers",
                "hypothesis": f"同时夹杂「{top['emotion']}」与「{second['emotion']}」两种复合层次，可由你亲自命名更贴切的感受。",
                "basis": "composite_emotion",
                "exclusive": False,
            })
    else:
        candidates.append({
            "id": "interp_neutral_or_unclear",
            "hypothesis": "当前文本未检测到明显的情绪报警信号，可能处于平稳状态或仅在陈述客观信息。",
            "basis": "no_strong_signal",
            "exclusive": False,
        })
        candidates.append({
            "id": "interp_implicit_context",
            "hypothesis": "如果这段话背后有未说出的感受，欢迎用你自己的词来命名，我会以你的命名为准。",
            "basis": "open_to_user_naming",
            "exclusive": False,
        })

    hypothesis_id = "emoh_" + hashlib.sha256(f"{norm_domain}:{raw_text}".encode("utf-8")).hexdigest()[:16]

    # 5. User naming correction chain (`replaces`, P7 prediction-error reduction)
    correction_chain: dict[str, Any] | None = None
    if isinstance(user_correction, dict) and str(user_correction.get("user_named_emotion") or "").strip():
        named = _sanitize_no_clinical(str(user_correction["user_named_emotion"]).strip())
        replaces_ref = str(user_correction.get("replaces") or previous_hypothesis_id or hypothesis_id)
        custom_intensity = user_correction.get("intensity_1_100")
        scaled_custom = (
            round(max(1.0, min(100.0, float(custom_intensity))), 1)
            if isinstance(custom_intensity, (int, float))
            else None
        )
        correction_chain = {
            "replaces": replaces_ref,
            "user_named_emotion": named,
            "intensity_1_100": scaled_custom,
            "note": _sanitize_no_clinical(str(user_correction.get("note") or "")),
            "prediction_error_status": "reduced_by_user_naming",
            "user_override_applied": True,
            "kind": "hypothesis",
            "origin_verified": False,
        }

    # 6. CR-20 5-axis restrained expression + WCD/PCD isolation via expression_policy
    expr_mode = "withhold" if norm_domain == "WCD" else ("normal" if requested_detail else "on_request")
    cstate = ContentState(
        ref=hypothesis_id,
        existence="present",
        confidence=None,
        access_score=None,
        expression=expr_mode,
    )
    pres = presentation(cstate, requested=requested_detail, authorized=lambda _: True, recheck=lambda: True)
    cr20_expression = {
        "domain": norm_domain,
        "verbosity": "withheld_in_wcd" if norm_domain == "WCD" else ("detailed_on_request" if requested_detail else "restrained_2_sentences"),
        "tone": "neutral_operational" if norm_domain == "WCD" else "warm_non_prescriptive",
        "analytical_depth": "none" if norm_domain == "WCD" else ("multi_hypothesis" if requested_detail else "light_checkin"),
        "clinical_label_guard": "strict_zero_diagnosis",
        "proactivity": "never_downgrade_wcd_gate" if norm_domain == "WCD" else "invite_user_naming",
        "render_companion_message": bool(pres and pres.render and norm_domain == "PCD"),
    }

    # 7. Strictly isolate any hardware/system metrics (NEVER spoof as user emotion)
    isolated_telemetry = dict(system_metrics) if isinstance(system_metrics, dict) and system_metrics else None

    result = {
        "ok": True,
        "hypothesis_id": hypothesis_id,
        "kind": "hypothesis",
        "status": "Candidate",
        "origin_verified": False,
        "claim_confidence_delta": 0,
        "execution_allowed": False,
        "domain": norm_domain,
        "companion_empathy_active": norm_domain == "PCD",
        "wcd_safety_gate_relaxed": False,
        "personality_verdict_emitted": False,
        "clinical_diagnosis_emitted": False,
        "hardware_spoofing_blocked": True,
        "system_telemetry_isolated": isolated_telemetry,
        "emotion_dimensions": dimensions,
        "candidate_interpretations": candidates,
        "non_unique_interpretations": len(candidates) >= 2,
        "association_assessment": assessment,
        "correction_chain": correction_chain,
        "cr20_expression": cr20_expression,
        "decoded_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    assert not _contains_clinical_term(result), "Clinical diagnosis label leaked into emotion decoder output"
    return result
