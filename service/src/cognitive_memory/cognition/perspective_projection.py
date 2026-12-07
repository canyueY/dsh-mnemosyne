"""Preserve attributed beliefs and context-bound translation hypotheses."""
from collections import defaultdict
from dataclasses import dataclass
from typing import Callable, Iterable, Literal, Mapping

from cognitive_memory.cognition.profile_scope import ProfileScope


@dataclass(frozen=True)
class Position:
    scope: ProfileScope
    ref: str
    topic: str
    actor: str
    role: Literal["user", "agent", "external"]
    meaning: str
    supports: bool
    source_refs: tuple[str, ...]
    agreement: str | None = None
    revision: int = 1
    supersedes: str | None = None


@dataclass(frozen=True)
class SharedView:
    user_beliefs: tuple[Position, ...]
    agent_assessments: tuple[Position, ...]
    external_evidence: tuple[Position, ...]
    shared_understanding: tuple[tuple[str, str], ...]
    unresolved_meanings: tuple[str, ...]
    superseded_refs: tuple[str, ...]


def compare_positions(positions: Iterable[Position], *, scope: ProfileScope, topic: str,
                      agent: str, visible: Callable[[Position], bool], recheck: Callable[[], bool],
                      scan_limit: int, source_visible: Callable[[str], bool],
                      revision_links: Mapping[str, frozenset[str]]) -> SharedView | None:
    if scan_limit < 1 or not topic.strip() or not agent.strip() or agent == scope.subject:
        raise ValueError("distinct agents and explicit topic required")
    if not recheck():
        return None
    selected = {}
    for i, item in enumerate(positions, 1):
        if i > scan_limit:
            return None
        if item.scope != scope or item.topic != topic or not visible(item):
            continue
        if (item.role not in {"user", "agent", "external"}
                or item.role == "user" and item.actor != scope.subject
                or item.role == "agent" and item.actor != agent
                or item.role == "external" and item.actor in {scope.subject, agent}
                or not all(x.strip() for x in (item.ref, item.meaning, item.actor))
                or not item.source_refs or not all(ref.strip() for ref in item.source_refs) or item.revision < 1):
            return None
        if not all(source_visible(ref) for ref in item.source_refs):
            return None
        if item.ref in selected and selected[item.ref] != item:
            return None
        selected[item.ref] = item
    rows = tuple(sorted(selected.values(), key=lambda item: item.ref))
    user = tuple(x for x in rows if x.role == "user")
    agent_rows = tuple(x for x in rows if x.role == "agent")
    external = tuple(x for x in rows if x.role == "external")

    successors = defaultdict(list)
    for row in rows:
        if row.supersedes is None:
            continue
        old = selected.get(row.supersedes)
        if old is None or (old.actor, old.role) != (row.actor, row.role) or old.revision >= row.revision:
            return None
        successors[old.ref].append(row)

    for ref, expected in revision_links.items():
        if ref in selected and not expected <= set((row.ref for row in successors.get(ref, ()))):
            return None
    forks = {ref for ref, alternatives in successors.items() if len(alternatives) > 1}
    conflicted = set(forks)
    for row in sorted(rows, key=lambda x: x.revision):
        if row.supersedes in conflicted:
            conflicted.add(row.ref)

    def confirmed(group):
        return {(x.meaning, x.agreement) for x in group if x.agreement and x.supports and x.ref not in successors}

    blocked = {x.meaning for x in (*user, *agent_rows) if not x.supports and x.ref not in successors}
    blocked.update(selected[ref].meaning for ref in conflicted)
    joint = tuple(sorted(item for item in confirmed(user) & confirmed(agent_rows) if item[0] not in blocked))
    active_meanings = {x.meaning for x in rows if x.ref not in successors} | blocked
    unresolved = tuple(sorted(active_meanings - {meaning for meaning, _ in joint}))
    result = SharedView(user, agent_rows, external, joint, unresolved, tuple(sorted(successors)))
    return result if all(visible(x) and all(source_visible(ref) for ref in x.source_refs)
                         for x in rows) and recheck() else None


@dataclass(frozen=True)
class MeaningRule:
    scope: ProfileScope
    ref: str
    utterance: str
    source_perspective: str
    target_perspective: str
    meaning: str
    context: tuple[tuple[str, str], ...]
    source_refs: tuple[str, ...]


@dataclass(frozen=True)
class InterpretationOptions:
    original: str
    source_perspective: str
    target_perspective: str
    status: Literal["hypothesis", "clarify", "unknown"]
    candidates: tuple[MeaningRule, ...]


def translate_candidates(original: str, rules: Iterable[MeaningRule], *, scope: ProfileScope, source_perspective: str,
                         target_perspective: str, context: dict[str, str], scan_limit: int,
                         visible: Callable[[MeaningRule], bool], source_visible: Callable[[str], bool],
                         recheck: Callable[[], bool]) -> InterpretationOptions | None:
    if scan_limit < 1 or not all(x.strip() for x in (original, source_perspective, target_perspective)):
        raise ValueError("explicit expression and perspectives required")
    if not recheck():
        return None
    possible = {}
    for i, rule in enumerate(rules, 1):
        if i > scan_limit:
            return None
        if (rule.scope != scope or rule.utterance != original or rule.source_perspective != source_perspective
                or rule.target_perspective != target_perspective or not visible(rule)):
            continue
        conditions = dict(rule.context)
        if (len(conditions) != len(rule.context) or not rule.ref.strip() or not rule.meaning.strip()
                or not all(key.strip() and value.strip() for key, value in rule.context)
                or not rule.source_refs or not all(ref.strip() for ref in rule.source_refs)):
            return None
        if any(key in context and context[key] != value for key, value in conditions.items()):
            continue
        if not all(source_visible(ref) for ref in rule.source_refs):
            return None
        if rule.ref in possible and possible[rule.ref] != rule:
            return None
        possible[rule.ref] = rule
    items = tuple(sorted(possible.values(), key=lambda x: x.ref))
    meanings = {item.meaning for item in items}
    known = any(all(context.get(k) == v for k, v in item.context) for item in items)
    status = "unknown" if not items else "hypothesis" if known and len(meanings) == 1 else "clarify"
    result = InterpretationOptions(original, source_perspective, target_perspective, status, items)
    return result if all(visible(item) and all(source_visible(ref) for ref in item.source_refs)
                         for item in items) and recheck() else None


PerspectiveLensName = Literal["tourist", "host", "translator"]


@dataclass(frozen=True)
class PerspectiveClarification:
    topic: str
    shared_view: SharedView
    lenses: dict[str, dict[str, object]]
    clarification_questions: tuple[str, ...]
    translation_options: InterpretationOptions | None = None
    kind: Literal["hypothesis"] = "hypothesis"
    origin_verified: bool = False
    claim_confidence_delta: int = 0
    never_assume_same_meaning: bool = True


def build_three_perspective_clarification(
    positions: Iterable[Position],
    *,
    scope: ProfileScope,
    topic: str,
    agent: str,
    visible: Callable[[Position], bool],
    recheck: Callable[[], bool],
    scan_limit: int,
    source_visible: Callable[[str], bool],
    revision_links: Mapping[str, frozenset[str]],
    utterance: str | None = None,
    meaning_rules: Iterable[MeaningRule] = (),
    source_perspective: str = "user",
    target_perspective: str = "agent",
    context: dict[str, str] | None = None,
    rule_visible: Callable[[MeaningRule], bool] | None = None,
) -> PerspectiveClarification | None:
    """P6 three-perspective clarification (tourist / host / translator) over compare_positions().

    Never assumes the other party's expression equals our interpretation; returns None
    whenever authorization or source visibility fails (zero leakage on revocation).
    """
    shared = compare_positions(
        positions,
        scope=scope,
        topic=topic,
        agent=agent,
        visible=visible,
        recheck=recheck,
        scan_limit=scan_limit,
        source_visible=source_visible,
        revision_links=revision_links,
    )
    if shared is None:
        return None

    translation: InterpretationOptions | None = None
    if utterance and utterance.strip():
        translation = translate_candidates(
            utterance.strip(),
            meaning_rules,
            scope=scope,
            source_perspective=source_perspective,
            target_perspective=target_perspective,
            context=dict(context or {}),
            scan_limit=scan_limit,
            visible=rule_visible or (lambda _: True),
            source_visible=source_visible,
            recheck=recheck,
        )
        if translation is None:
            return None

    user_meanings = [p.meaning for p in shared.user_beliefs if p.ref not in shared.superseded_refs]
    agent_meanings = [p.meaning for p in shared.agent_assessments if p.ref not in shared.superseded_refs]
    external_meanings = [p.meaning for p in shared.external_evidence if p.ref not in shared.superseded_refs]
    unresolved = list(shared.unresolved_meanings)

    lenses: dict[str, dict[str, object]] = {
        "tourist": {
            "role": "外来请教者",
            "principle": "不先入为主，向对方请教当地语境与背后前提",
            "focus_meanings": user_meanings or unresolved,
            "prompt": f"在「{topic}」这件事上，想先向你确认：你提到的背景和前提是什么？",
        },
        "host": {
            "role": "语境理解者",
            "principle": "把差异放回对方熟悉的语境中理解，不把自己的默认当成唯一标准",
            "focus_meanings": agent_meanings or unresolved,
            "prompt": f"把不同看法放回各自语境里看，各方关注点存在差异（未决项 {len(unresolved)} 条），暂不强行定论。",
        },
        "translator": {
            "role": "双向转述者",
            "principle": "用对方的语言转述习惯与关切，缓解表达错位",
            "focus_meanings": external_meanings or unresolved,
            "candidate_translations": [r.meaning for r in translation.candidates] if translation else [],
            "prompt": (
                f"如果把刚才关于「{topic}」的表达换一种方式转述，是否更接近你原本想表达的意思？"
                if unresolved or (translation and translation.status != "hypothesis")
                else f"双方目前在「{topic}」上有初步共识，仍以你的最新确认为准。"
            ),
        },
    }

    questions: list[str] = []
    if unresolved:
        questions.append(
            f"关于「{topic}」，目前有未完全对齐的含义（{', '.join(unresolved[:3])}）；你原本最想强调的是哪一层意思？"
        )
    if translation and translation.status in {"clarify", "unknown"}:
        questions.append(
            f"「{translation.original}」在不同语境下可能有多种理解，你在这里更偏向哪一种？"
        )
    if not questions:
        questions.append(f"目前对「{topic}」的理解是否与你的本意一致？如有偏差可以直接纠正。")

    if not recheck():
        return None
    return PerspectiveClarification(
        topic=topic,
        shared_view=shared,
        lenses=lenses,
        clarification_questions=tuple(questions),
        translation_options=translation,
    )
