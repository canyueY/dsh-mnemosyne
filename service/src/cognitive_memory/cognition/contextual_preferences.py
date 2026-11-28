"""Scoped preference projections using authorized immutable records."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Iterable, Literal

from cognitive_memory.cognition.profile_scope import ProfileScope, absolute_time as _utc


@dataclass(frozen=True)
class PreferenceRecord:
    ref: str
    origin: str
    scope: ProfileScope
    topic: str
    value: str
    source: Literal["user_statement", "observed_behavior", "inference"]
    supports: bool
    recorded_at: datetime
    valid_until: datetime | None = None
    replaces: str | None = None


@dataclass(frozen=True)
class ValueEvidence:
    value: str
    supporting_roots: frozenset[str]
    counter_roots: frozenset[str]
    ambiguous_roots: frozenset[str]
    source_refs: tuple[str, ...]
    conditional_frequency: float | None


@dataclass(frozen=True)
class PreferenceView:
    scope: ProfileScope
    topic: str
    status: Literal["declared", "hypothesis", "ambiguous", "unknown"]
    value: str | None
    evidence: tuple[ValueEvidence, ...]
    competing_refs: tuple[str, ...]


def project_preference(records: Iterable[PreferenceRecord], *, scope: ProfileScope, topic: str,
                       as_of: datetime, enabled: bool, min_roots: int, scan_limit: int,
                       visible: Callable[[PreferenceRecord], bool], recheck: Callable[[], bool],
                       withdrawn: frozenset[str] = frozenset(),
                       withdrawn_origins: frozenset[str] = frozenset(),
                       superseded_refs: frozenset[str] = frozenset()) -> PreferenceView | None:
    """Caller provides the current authorized snapshot and governed withdrawal references.

    Return None for disabled, incomplete correction chains, budget exhaustion,
    and changed authorization. A correction remains effective as a
    supersession after its replacement value expires. If governance removed
    a correction record, pass its historical suppression via superseded_refs.
    """
    at = _utc(as_of)
    if not topic.strip() or min(min_roots, scan_limit) < 1:
        raise ValueError("invalid preference policy")
    if not enabled or not recheck():
        return None
    relevant: dict[str, PreferenceRecord] = {}
    for i, row in enumerate(records, 1):
        if i > scan_limit:
            return None
        if (row.scope != scope or row.topic != topic or row.ref in withdrawn or row.origin in withdrawn_origins
                or row.source == "inference"
                or not visible(row) or _utc(row.recorded_at) > at):
            continue
        if not row.ref.strip() or not row.origin.strip() or not row.value.strip():
            raise ValueError("missing preference reference, root or value")
        if row.source not in {"user_statement", "observed_behavior"}:
            raise ValueError("unsupported preference source")
        if row.valid_until is not None and _utc(row.valid_until) <= _utc(row.recorded_at):
            raise ValueError("invalid preference validity")
        if row.ref in relevant and relevant[row.ref] != row:
            raise ValueError("conflicting preference record identity")
        relevant[row.ref] = row

    superseded = set(withdrawn | superseded_refs)
    for row in relevant.values():
        if row.replaces is None:
            continue
        old = relevant.get(row.replaces)
        if (row.source != "user_statement" or old is not None and _utc(old.recorded_at) >= _utc(row.recorded_at)):
            return None
        if old is None and row.replaces not in (withdrawn | superseded_refs):
            return None
        superseded.add(row.replaces)

    active = [row for row in relevant.values()
              if row.ref not in superseded and (row.valid_until is None or at < _utc(row.valid_until))]
    by_value = defaultdict(list)
    for row in active:
        by_value[row.value].append(row)

    statements, explicit_conflicts = set(), set()
    hypotheses = set()
    evidence = []
    for value, observations in sorted(by_value.items()):
        support = {row.origin for row in observations if row.supports}
        counter = {row.origin for row in observations if not row.supports}
        behavior_support = {row.origin for row in observations if row.supports and row.source == "observed_behavior"}
        behavior_counter = {row.origin for row in observations if not row.supports and row.source == "observed_behavior"}
        positives = behavior_support - behavior_counter
        negatives = behavior_counter - behavior_support
        size = len(positives | negatives)
        explicit = {row.supports for row in observations if row.source == "user_statement"}
        if True in explicit:
            statements.add(value)
            if False in explicit:
                explicit_conflicts.add(value)
        if not counter and len(positives) >= min_roots:
            hypotheses.add(value)
        evidence.append(ValueEvidence(value, frozenset(support-counter), frozenset(counter-support),
                                      frozenset(support & counter), tuple(sorted(row.ref for row in observations)),
                                      len(positives)/size if size >= min_roots else None))

    status, value = "unknown", None
    if explicit_conflicts or len(statements) > 1:
        status = "ambiguous"
    elif statements:
        status, value = "declared", next(iter(statements))
    elif len(hypotheses) > 1 or any(e.supporting_roots and e.counter_roots or e.ambiguous_roots for e in evidence):
        status = "ambiguous"
    elif hypotheses:
        status, value = "hypothesis", next(iter(hypotheses))
    competing = tuple(sorted(row.ref for row in active if value is not None and
                             (row.value != value and row.supports or row.value == value and not row.supports)))
    view = PreferenceView(scope, topic, status, value, tuple(evidence), competing)
    return view if all(visible(row) for row in relevant.values()) and recheck() else None
