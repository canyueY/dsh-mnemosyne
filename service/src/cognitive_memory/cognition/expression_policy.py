"""Keep existence, assessment, recall, presentation and access separate."""
from dataclasses import dataclass
from math import isfinite
from typing import Callable, Iterable, Literal


@dataclass(frozen=True)
class ContentState:
    ref: str
    existence: Literal["present", "withdrawn", "deleted", "unknown"]
    confidence: float | None
    access_score: float | None
    expression: Literal["normal", "on_request", "withhold"]

    def __post_init__(self):
        if not self.ref.strip() or self.existence not in {"present", "withdrawn", "deleted", "unknown"}:
            raise ValueError("invalid content identity or existence")
        if self.expression not in {"normal", "on_request", "withhold"}:
            raise ValueError("invalid expression policy")
        if any(v is not None and (not isfinite(v) or not 0 <= v <= 1)
               for v in (self.confidence, self.access_score)):
            raise ValueError("finite probability and accessibility required")


@dataclass(frozen=True)
class Presentation:
    state: ContentState
    render: bool


def presentation(state: ContentState, *, requested: bool, authorized: Callable[[str], bool],
                 recheck: Callable[[], bool]) -> Presentation | None:
    if not recheck() or not authorized(state.ref):
        return None
    show = state.existence == "present" and (
        state.expression == "normal" or state.expression == "on_request" and requested)
    return Presentation(state, show) if authorized(state.ref) and recheck() else None


@dataclass(frozen=True, order=True)
class RevisionRef:
    bank: str
    ref: str
    revision: int

    def __post_init__(self):
        if not self.bank.strip() or not self.ref.strip() or type(self.revision) is not int or self.revision < 0:
            raise ValueError("explicit Bank, reference and revision required")


@dataclass(frozen=True)
class RemovalPlan:
    target: RevisionRef
    impacted: tuple[RevisionRef, ...]
    graph_revision: str
    requires_governance: bool = True


def plan_removal(target: RevisionRef, *, readable: Callable[[RevisionRef], bool],
                 may_propose_removal: Callable[[RevisionRef], bool],
                 direct_dependents: Callable[[RevisionRef], Iterable[RevisionRef] | None],
                 recheck: Callable[[], bool], graph_revision: Callable[[], str | None], node_limit: int, edge_limit: int) -> RemovalPlan | None:
    """Read a complete revision-pinned reverse dependency closure; do not apply changes."""
    if node_limit < 1 or edge_limit < 0:
        raise ValueError("invalid removal scan limit")
    if not recheck() or not may_propose_removal(target):
        return None
    snapshot = graph_revision()
    if not snapshot:
        return None
    stack = [target]
    scheduled = {target}
    revisions = {}
    edges = 0
    while stack:
        node = stack.pop()
        identity = (node.bank, node.ref)
        if not readable(node) or revisions.get(identity, node.revision) != node.revision:
            return None
        revisions[identity] = node.revision
        neighbors = direct_dependents(node)
        if neighbors is None:
            return None
        for neighbor in neighbors:
            edges += 1
            if edges > edge_limit:
                return None
            if neighbor not in scheduled:
                if len(scheduled) == node_limit:
                    return None
                scheduled.add(neighbor)
                stack.append(neighbor)
    if (not all(readable(ref) for ref in sorted(scheduled)) or not may_propose_removal(target)
            or graph_revision() != snapshot or not recheck()):
        return None
    return RemovalPlan(target, tuple(sorted(scheduled - {target})), snapshot)
