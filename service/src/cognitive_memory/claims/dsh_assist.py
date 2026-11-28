# -*- coding: utf-8 -*-
"""DSH/pet LLM assist for unresolved Claims.

Extracts at most one Atom. Never invents time/confidence. Never Verified.
Modal/quantifier and test markers stay unresolved.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from cognitive_memory.claims.ast import AST_VERSION, Atom, ClaimAST, Negation, Unresolved

_MODAL = re.compile(r"可能|或许|大概|必须|应该|必然|所有人|每个人|全部")
_TEST_NOISE = re.compile(r"FULL_CIRCUIT|SELFTEST|测试标记|ADMIN_SELFTEST")
_LIKE_OK = re.compile(r"喜欢|喜爱|爱听|偏好")


def _workspace_config() -> dict[str, Any]:
    env = os.environ.get("DSH_PET_CONFIG") or os.environ.get("MURASAME_CONFIG")
    candidates: list[Path] = []
    if env:
        candidates.append(Path(env))
    here = Path(__file__).resolve()
    for i in range(2, 8):
        if i < len(here.parents):
            candidates.append(here.parents[i] / "config.json")
    ws = os.environ.get("DSH_WORKSPACE")
    if ws:
        candidates.append(Path(ws) / "config.json")
    for path in candidates:
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(data, dict):
                return data
    return {}


def _channels(cfg: dict[str, Any]) -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    ds = str(cfg.get("deepseek_api_key") or "").strip()
    if ds:
        out.append(
            (
                "https://api.deepseek.com/v1/chat/completions",
                ds,
                str(cfg.get("deepseek_chat_model") or "deepseek-chat"),
            )
        )
    gkeys = [str(cfg.get("gitcode_api_key") or "").strip()]
    extra = cfg.get("gitcode_api_keys") or []
    if isinstance(extra, list):
        gkeys.extend(str(x).strip() for x in extra)
    gmodel = str(cfg.get("gitcode_chat_model") or "deepseek-ai/DeepSeek-V4-Flash")
    for key in dict.fromkeys([k for k in gkeys if k]):
        out.append(("https://api-ai.gitcode.com/v1/chat/completions", key, gmodel))
    ms = str(cfg.get("modelscope_api_key") or "").strip()
    if ms:
        out.append(
            (
                "https://api-inference.modelscope.cn/v1/chat/completions",
                ms,
                str(cfg.get("modelscope_chat_model") or "Qwen/Qwen3-8B"),
            )
        )
    op = str(cfg.get("openrouter_api_key") or "").strip()
    if op:
        out.append(
            (
                "https://openrouter.ai/api/v1/chat/completions",
                op,
                str(cfg.get("openrouter_chat_model") or "qwen/qwen-2.5-7b-instruct:free"),
            )
        )
    return out


def _post_chat(url: str, key: str, model: str, messages: list[dict[str, str]]) -> str:
    payload = json.dumps(
        {
            "model": model,
            "messages": messages,
            "temperature": 0,
            "max_tokens": 700,
        },
        ensure_ascii=False,
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    choice = (raw.get("choices") or [{}])[0]
    content = ((choice.get("message") or {}).get("content")) or ""
    if isinstance(content, list):
        return "".join(
            str(b.get("text") or "") for b in content if isinstance(b, dict)
        ).strip()
    return str(content).strip()


def _extract_json(text: str) -> Any:
    blob = text.strip()
    if blob.startswith("```"):
        blob = re.sub(r"^```(?:json)?", "", blob).strip()
        blob = re.sub(r"```$", "", blob).strip()
    start = blob.find("{")
    arr = blob.find("[")
    if arr != -1 and (start == -1 or arr < start):
        start = arr
        end = blob.rfind("]")
    else:
        end = blob.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no_json")
    return json.loads(blob[start : end + 1])


_SYSTEM = """你是 DSH 桌宠的命题抽取器，服务 Mnemosyne Memory Bank。
只根据原文抽取 0 或 1 条可验证命题。禁止编造时间、置信度、没写过的对象。
规则：
- 原文含 可能/或许/大概/必须/应该/必然/所有人/每个人/全部 → status=unresolved
- 测试标记、SELFTEST、FULL_CIRCUIT、无主谓闲聊 → unresolved
- 红心/常听/播放频率 ≠ 喜欢；用 predicate=常听 或 关注，modality=behavior
- 番剧缓存/评分榜 ≠ 已看完；用 关注，不要 看过
- 明确「喜欢/爱听」才可用 喜欢
- 位置仅在原文出现地名时可用 位于
- 推断必须 inferred=true
输出 JSON 数组，每项：
{"id":"...","status":"atom|unresolved","subject":"用户","predicate":"","arguments":["..."],"modality":"preference|behavior|fact|unknown","inferred":true}
"""


def _unresolved(text: str, reason: str) -> ClaimAST:
    return ClaimAST(
        ast_version=AST_VERSION,
        root=Unresolved(
            raw_text=text,
            missing_fields=["stable_predicate"],
            parse_attempts=["dsh_assist"],
            reason_codes=[reason],
        ),
        surface=text,
        scope={"epistemic": "model_assisted", "inferred": True},
    )


def ast_from_assist_row(text: str, row: dict[str, Any]) -> ClaimAST:
    status = str(row.get("status") or "unresolved").strip().lower()
    if _TEST_NOISE.search(text or "") or _MODAL.search(text or ""):
        if not str(text).startswith("[music:inference]"):
            return _unresolved(text, "modal_or_test_kept_unresolved")
    if status != "atom":
        return _unresolved(text, str(row.get("reason") or "dsh_unresolved"))
    sub = str(row.get("subject") or "用户").strip() or "用户"
    pred = str(row.get("predicate") or "").strip()
    args = row.get("arguments") if isinstance(row.get("arguments"), list) else []
    args_s = [str(a).strip() for a in args if str(a).strip()]
    if not pred or not args_s:
        return _unresolved(text, "dsh_missing_predicate_or_object")
    obj = args_s[0]
    if len(obj) > 80 or obj == (text or "").strip():
        return _unresolved(text, "dsh_object_is_whole_text")
    if pred in {"喜欢", "喜爱", "爱听", "偏好"} and not _LIKE_OK.search(text or ""):
        pred = "关注"
    modality = str(row.get("modality") or "unknown")
    atom = Atom(subject=sub, predicate=pred, arguments=args_s[:3], modality=modality)
    root: Atom | Negation = atom
    if str(row.get("negated") or "").lower() in {"1", "true", "yes"}:
        root = Negation(target=atom)
    return ClaimAST(
        ast_version=AST_VERSION,
        root=root,
        surface=text,
        scope={
            "epistemic": "model_assisted",
            "inferred": True,
            "weak_signal": pred in {"常听", "关注", "讨论"},
            "assist": "dsh",
            "not_absolute_truth": True,
        },
    )


def assist_parse_batch(
    items: list[dict[str, str]],
    *,
    chat_fn=None,
) -> dict[str, ClaimAST]:
    """Map claim_id -> AST. Missing/failed ids omitted (caller keeps unresolved)."""
    if not items:
        return {}
    lines = []
    for it in items:
        cid = str(it.get("id") or "")
        text = str(it.get("text") or "")[:500]
        lines.append(f"- id={cid}\n  text={text}")
    user = "抽取下列记忆为命题：\n" + "\n".join(lines)
    if chat_fn is None:
        cfg = _workspace_config()
        channels = _channels(cfg)
        if not channels:
            return {}
        last_err: Exception | None = None
        content = ""
        for url, key, model in channels:
            try:
                content = _post_chat(
                    url,
                    key,
                    model,
                    [
                        {"role": "system", "content": _SYSTEM},
                        {"role": "user", "content": user},
                    ],
                )
                if content:
                    break
            except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, json.JSONDecodeError) as exc:
                last_err = exc
                continue
        if not content:
            _ = last_err
            return {}
    else:
        content = chat_fn(_SYSTEM, user)
    try:
        data = _extract_json(content)
    except (ValueError, json.JSONDecodeError):
        return {}
    if isinstance(data, dict) and "id" in data:
        data = [data]
    if not isinstance(data, list):
        return {}
    by_id = {str(it.get("id") or ""): str(it.get("text") or "") for it in items}
    out: dict[str, ClaimAST] = {}
    for row in data:
        if not isinstance(row, dict):
            continue
        cid = str(row.get("id") or "")
        if cid not in by_id:
            continue
        out[cid] = ast_from_assist_row(by_id[cid], row)
    return out
