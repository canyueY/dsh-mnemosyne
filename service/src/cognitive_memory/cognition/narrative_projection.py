"""Chronological episode and user-owned interpretation projection."""
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Iterable, Literal, Mapping

from cognitive_memory.cognition.profile_scope import ProfileScope, absolute_time


@dataclass(frozen=True)
class NarrativeEpisode:
    scope: ProfileScope
    ref: str
    occurred_at: datetime | None
    recorded_at: datetime
    observation_refs: tuple[str, ...]


@dataclass(frozen=True)
class Interpretation:
    scope: ProfileScope
    ref: str
    actor: str
    source: Literal["user", "agent"]
    text: str
    goal: str
    recorded_at: datetime
    supporting_episodes: tuple[str, ...]
    counter_episodes: tuple[str, ...] = ()
    confirmed: bool = False
    supersedes: str | None = None


@dataclass(frozen=True)
class NarrativeEntry:
    interpretation: Interpretation
    status: Literal["user_interpretation", "candidate", "superseded", "conflicted"]


@dataclass(frozen=True)
class Narrative:
    scope: ProfileScope
    episodes: tuple[NarrativeEpisode, ...]
    interpretations: tuple[NarrativeEntry, ...]
    unresolved_revisions: tuple[str, ...]


def project_narrative(episodes: Iterable[NarrativeEpisode], interpretations: Iterable[Interpretation],
                      *, scope: ProfileScope, as_of: datetime, scan_limit: int,
                      visible: Callable[[NarrativeEpisode | Interpretation], bool],
                      reference_visible: Callable[[str], bool],
                      recheck: Callable[[], bool],
                      revision_links: Mapping[str, frozenset[str]]) -> Narrative | None:
    if scan_limit < 1:
        raise ValueError("positive scan limit required")
    if not recheck():
        return None
    at = absolute_time(as_of)
    events = {}
    views = {}
    count = 0
    for records, target in ((episodes, events), (interpretations, views)):
        for row in records:
            count += 1
            if count > scan_limit:
                return None
            if row.scope != scope or not visible(row) or absolute_time(row.recorded_at) > at:
                continue
            if not row.ref.strip() or row.ref in target and target[row.ref] != row:
                return None
            target[row.ref] = row
    for episode in events.values():
        if episode.occurred_at is not None and absolute_time(episode.occurred_at) > absolute_time(episode.recorded_at):
            return None
        if not episode.observation_refs or not all(ref.strip() and reference_visible(ref) for ref in episode.observation_refs):
            return None

    def user_owned(row):
        return row.actor == scope.subject and row.source == "user" and row.confirmed

    revisions: dict[str, list[str]] = {}
    for row in views.values():
        refs = set(row.supporting_episodes) | set(row.counter_episodes)
        if not row.text.strip() or not row.supporting_episodes or not refs <= events.keys():
            return None
        if any(absolute_time(events[ref].recorded_at) > absolute_time(row.recorded_at) for ref in refs):
            return None
        if row.supersedes is not None:
            old = views.get(row.supersedes)
            if (not user_owned(row) or old is None
                    or absolute_time(old.recorded_at) >= absolute_time(row.recorded_at)):
                return None
            revisions.setdefault(old.ref, []).append(row.ref)
    for ref, expected in revision_links.items():
        if ref in views and not expected <= set(revisions.get(ref, ())):
            return None
    forks = {ref for ref, successors in revisions.items() if len(successors) > 1}
    ordered = sorted(views.values(), key=lambda row: (absolute_time(row.recorded_at), row.ref))
    conflicted = set(forks)
    for row in ordered:
        if row.supersedes in conflicted:
            conflicted.add(row.ref)
    result = Narrative(
        scope,
        tuple(sorted(events.values(), key=lambda row: (
            row.occurred_at is None, absolute_time(row.occurred_at) if row.occurred_at is not None else at, row.ref
        ))),
        tuple(NarrativeEntry(row, "superseded" if row.ref in revisions
                             else "conflicted" if row.ref in conflicted
                             else "user_interpretation" if user_owned(row) else "candidate")
              for row in ordered),
        tuple(sorted(forks)),
    )
    if not all(visible(row) for row in (*events.values(), *views.values())):
        return None
    if not all(reference_visible(ref) for row in events.values() for ref in row.observation_refs):
        return None
    return result if recheck() else None
