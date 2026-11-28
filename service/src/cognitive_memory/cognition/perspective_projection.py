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
