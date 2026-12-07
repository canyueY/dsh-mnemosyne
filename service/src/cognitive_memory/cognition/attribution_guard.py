# -*- coding: utf-8 -*-
"""N2 Attribution Bias Guard & Constructive Reflection (Notes P9-P10).

- Fundamental Attribution Error (FAE) guard: injects uncertainty elasticity +
  role-reversal prompt whenever a statement attributes outcomes unilaterally to
  a person's fixed trait/character.
- Self-Serving Bias constructive reflection: outputs a strict 3-stage reflection
  (objective recognition -> controllable/uncontrollable variables -> shared-goal next steps).
- Strictly read-only hypothesis (`kind = "hypothesis"`, `origin_verified = False`,
  `claim_confidence_delta = 0`, never writes verified Claims).
"""
from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any

# Patterns signaling unilateral person / fixed-trait blaming (Fundamental Attribution Error risk).
_FAE_BLAME_PATTERNS = (
    re.compile(r"(?:他|她|对方|他们|某人|同事|队友|这人)(?:就是|向来|一贯|总是|本来就|简直)?(?:太|很|真)?(?:懒|蠢|笨|自私|敷衍|不负责任|不靠谱|能力不行|性格差|情商低|故意|恶意|糟糕)", re.U),
    re.compile(r"(?:全怪|都是|全是)(?:他|她|对方|他们|你)(?:的错|害的|导致)", re.U),
    re.compile(r"\b(?:he|she|they)\s+(?:is|are|was|were)\s+(?:just\s+|always\s+)?(?:lazy|incompetent|selfish|careless|irresponsible|stupid|terrible|bad)\b", re.I),
    re.compile(r"\b(?:it(?:'s|\s+is|\s+was)\s+all\s+(?:his|her|their|your)\s+fault)\b", re.I),
)

# Patterns signaling self-serving asymmetry (credit to self, blame to external/others).
_SELF_SERVING_PATTERNS = (
    re.compile(r"(?:我做得很好|全靠我|多亏我).*(?:但|但是|结果|只是|可惜).*(?:他们|对方|环境|运气|别人)", re.U),
    re.compile(r"(?:成功|赢|做好).*(?:因为我|靠我自己)|(?:失败|搞砸|出问题).*(?:怪别人|环境太差|运气不好|对方拖后腿)", re.U),
    re.compile(r"\b(?:i\s+did\s+great|my\s+skill).*(?:their\s+fault|bad\s+luck|unfair)\b", re.I),
)


def reflect_attribution(
    statement: str,
    *,
    domain: str = "PCD",
    shared_goal: str = "",
    known_efforts: list[str] | None = None,
    controllable_variables: list[str] | None = None,
    uncontrollable_variables: list[str] | None = None,
    participants: list[str] | None = None,
) -> dict[str, Any]:
    """Run P9 FAE guard + P10 3-stage constructive reflection (read-only hypothesis)."""
    norm_domain = "WCD" if str(domain or "").upper() == "WCD" else "PCD"
    text = str(statement or "").strip()

    fae_triggered = any(pat.search(text) for pat in _FAE_BLAME_PATTERNS)
    self_serving_signal = any(pat.search(text) for pat in _SELF_SERVING_PATTERNS)

    fae_guard = {
        "triggered": fae_triggered,
        "bias_risk": "fundamental_attribution_error" if fae_triggered else "low",
        "uncertainty_elasticity_reminder": (
            "提醒：当前判断仅是基于有限线索的倾向性推测，并非完整事实，仍有未确认的情境变量（如信息差、时间压力或外部约束）。"
            if fae_triggered
            else "当前未检测到明显单边人格归责，仍建议保留情境变量弹性。"
        ),
        "role_reversal_prompt": (
            "角色代入：如果由『我』处在相同的信息、资源与时间条件下处理这件事，是否也可能遇到类似阻碍或做出相近选择？"
            if fae_triggered
            else None
        ),
        "unverified_situational_variables": [
            "双方掌握的上下文信息是否对称",
            "当时是否存在外部资源、时间或协作依赖约束",
            "目标优先级在当时是否已明确对齐",
        ] if fae_triggered else [],
    }

    # P10 Three-Stage Constructive Reflection
    goal_text = shared_goal.strip() if shared_goal and shared_goal.strip() else "把当前问题往前推进并让协作/状态变得更好"
    efforts = [str(e).strip() for e in (known_efforts or []) if str(e).strip()] or [
        "先客观认可各方在当前条件下已投入的努力与已知事实，不因局部偏差全盘否定。"
    ]
    ctrl = [str(v).strip() for v in (controllable_variables or []) if str(v).strip()] or [
        "信息同步节奏与关键前提的提前书面确认",
        "明确下一步分工、验收标准与检查节点",
    ]
    unctrl = [str(v).strip() for v in (uncontrollable_variables or []) if str(v).strip()] or [
        "外部依赖变更、突发环境干扰或当时尚未可见的约束条件"
    ]
    actors = [str(p).strip() for p in (participants or []) if str(p).strip()] or ["我方", "协作方"]

    next_steps = [
        {"actor": actors[0], "action": f"围绕「{goal_text}」补充清晰前提并确认一个可立即验证的小步骤。"},
        {"actor": actors[1] if len(actors) > 1 else "相关方", "action": "同步各自面临的真实限制条件，共同调整配合方式而非互相追责。"},
    ]

    constructive_reflection = {
        "self_serving_bias_flagged": self_serving_signal,
        "blame_loop_avoided": True,
        "stage_1_objective_recognition": {
            "title": "先客观认可已知努力与事实",
            "items": efforts,
        },
        "stage_2_variables_breakdown": {
            "title": "理性拆解可控与不可控变量",
            "controllable_variables": ctrl,
            "uncontrollable_variables": unctrl,
            "asymmetry_check": "避免将顺利全归因于内部稳定优势、将受挫全归因于外部或他人缺陷。",
        },
        "stage_3_shared_goal_next_steps": {
            "title": "面向共同目标：下一步谁可以做什么",
            "shared_goal": goal_text,
            "actionable_next_steps": next_steps,
        },
    }

    return {
        "ok": True,
        "kind": "hypothesis",
        "status": "Candidate",
        "origin_verified": False,
        "claim_confidence_delta": 0,
        "writes_verified_claim": False,
        "execution_allowed": False,
        "domain": norm_domain,
        "fae_guard": fae_guard,
        "constructive_reflection": constructive_reflection,
        "reflected_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
