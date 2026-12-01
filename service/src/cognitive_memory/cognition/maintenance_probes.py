"""Read-only probes over revision-bound synthetic or explicitly supplied snapshots."""
from dataclasses import dataclass
from datetime import datetime

from cognitive_memory.cognition.maintenance_sandbox import Finding, MaintenanceJob, MaintenanceKind
from cognitive_memory.cognition.profile_scope import ProfileScope, absolute_time
from cognitive_memory.cognition.runtime_control import Fraction
from cognitive_memory.cognition.selective_replay import (
    ReplayDraft, ReplayJob, ReplayPolicy, ReplayTag, replay,
)


@dataclass(frozen=True)
class ReplayInput:
    tags: frozenset[ReplayTag]


@dataclass(frozen=True)
class LineageInput:
    source_refs: frozenset[str]
    reachable_refs: frozenset[str]


@dataclass(frozen=True)
class ConflictInput:
    # The loader has already grouped claims by proposition, validity and scope.
    active_polarities: frozenset[bool] | None


@dataclass(frozen=True)
class ExpiryInput:
    valid_to: datetime | None
    known_open_ended: bool = False


@dataclass(frozen=True)
class SchemaInput:
    required_slots: frozenset[str]
    observed_slots: frozenset[str]
    matched_exclusions: frozenset[str]


@dataclass(frozen=True)
class IndexInput:
    reachability: Fraction
    snapshot_version: str
    expected_version: str


@dataclass(frozen=True)
class StrategyInput:
    expiry: ExpiryInput
    depends_on_version: str
    active_dependency_version: str | None


@dataclass(frozen=True)
class ExperimentInput:
    independent_groups: int
    minimum_groups: int
    registered_baseline: bool
    known_failure_case: bool


@dataclass(frozen=True)
class ProbeInput:
    scope: ProfileScope
    ref: str
    revision: int
    state: ReplayInput | LineageInput | ConflictInput | ExpiryInput | SchemaInput | IndexInput | StrategyInput | ExperimentInput


def _expiry(state: ExpiryInput, now: datetime) -> Finding:
    if state.valid_to is None:
        return Finding.CLEAR if state.known_open_ended else Finding.REVIEW
    return Finding.REVIEW if absolute_time(state.valid_to) <= now else Finding.CLEAR


def inspect_snapshot(job: MaintenanceJob, snapshot: ProbeInput, *, as_of: datetime) -> Finding:
    """Return only a redacted finding. Time, coverage and missing evidence stay explicit."""
    if (job.scope, job.ref, job.revision) != (snapshot.scope, snapshot.ref, snapshot.revision):
        raise ValueError("stale or foreign maintenance snapshot")
    at = absolute_time(as_of)
    state = snapshot.state
    match job.kind, state:
        case MaintenanceKind.REPLAY, ReplayInput(tags):
            if not tags:
                return Finding.CLEAR
            policy = ReplayPolicy("cca7-read-only", {tag: 1.0 for tag in tags}, 0.0, 0.0, True,
                                  budget=1, max_jobs=1, max_scan=1, max_attempts=1, failure_limit=1, timeout=1.0)
            # The outer runner already metered and authorized this one job.
            result = replay((ReplayJob(job.ref, job.revision, job.group, tags),), policy,
                            visible=lambda _: True, lease_current=lambda: True,
                            executor=lambda row: ReplayDraft(row.ref, "tagged_for_review"))
            if not result.drafts:
                raise RuntimeError("replay probe did not finish")
            return Finding.PROPOSAL
        case MaintenanceKind.LINEAGE, LineageInput(sources, reachable):
            return Finding.CLEAR if sources and sources <= reachable else Finding.REVIEW
        case MaintenanceKind.CONFLICT, ConflictInput(polarities):
            return Finding.REVIEW if polarities is None or len(polarities) > 1 else Finding.CLEAR
        case MaintenanceKind.EXPIRY, ExpiryInput():
            return _expiry(state, at)
        case MaintenanceKind.SCHEMA, SchemaInput(required, observed, exclusions):
            return Finding.CLEAR if required <= observed and not exclusions else Finding.REVIEW
        case MaintenanceKind.INDEX, IndexInput(coverage, observed, expected):
            return Finding.CLEAR if coverage.rate == 1 and observed and observed == expected else Finding.REVIEW
        case MaintenanceKind.STRATEGY, StrategyInput(expiry, required, active):
            return _expiry(expiry, at) if required and required == active else Finding.REVIEW
        case MaintenanceKind.EXPERIMENT, ExperimentInput(groups, minimum, baseline, failure):
            return Finding.PROPOSAL if groups >= minimum > 0 and baseline and failure else Finding.REVIEW
        case _:
            raise ValueError("probe metadata does not match maintenance kind")
