"""Bounded lineage query over an authorized, revision-pinned projection."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from cognitive_memory.evidence.source_contract import SourceRef, SourceRole


@dataclass(frozen=True)
class LineageRef:
    object_id: str
    bank_id: str
    revision: str


@dataclass(frozen=True)
class LineageNode:
    ref: LineageRef
    parents: tuple[LineageRef, ...] = ()
    # Must be the independent origin group from a validated source record.
    origin_group: str | None = None
    synthetic: bool = False
    processor_version: str | None = None

    @classmethod
    def from_validated_source(cls, ref: LineageRef, source: SourceRef) -> LineageNode:
        """Use stable root identity, not each summary's version, for independence."""
        if (source.bank_id != ref.bank_id or not source.certified_root
                or source.source_role == SourceRole.DERIVED_SUMMARY):
            return cls(ref)
        return cls(ref, origin_group=source.root_source_id)


@dataclass(frozen=True)
class LineageResult:
    groups: frozenset[str] | None
    reason: str | None = None


def independent_origins(
    target: LineageRef,
    resolve_visible: Callable[[LineageRef], LineageNode | None],
    recheck_snapshot: Callable[[], bool],
    *,
    max_nodes: int,
    max_depth: int,
    max_edges: int,
) -> LineageResult:
    """Resolve authorizes each edge before dereference; recheck includes all touched revisions.

    All-or-nothing output. Groups are trusted source-contract data, not claims
    provided by external callers. Failure codes never contain object identifiers.
    """
    if max_nodes < 1 or min(max_depth, max_edges) < 0:
        raise ValueError("invalid lineage budget")
    active: set[LineageRef] = set()
    completed: dict[LineageRef, int] = {}
    revisions: dict[tuple[str, str], str] = {}
    groups: set[str] = set()
    # Stack frames carry one iterator per active node, so a wide node cannot
    # allocate an unbounded pending work list before the edge check.
    stack = []
    ref = target
    edge_count = 0
    while True:
        depth = len(stack)
        if depth > max_depth:
            return LineageResult(None, "budget_exhausted")
        if ref in active:
            return LineageResult(None, "cycle")
        if ref in completed:
            height = completed[ref]
            if depth + height > max_depth:
                return LineageResult(None, "budget_exhausted")
        else:
            if len(active) + len(completed) >= max_nodes:
                return LineageResult(None, "budget_exhausted")
            node = resolve_visible(ref)
            identity = (ref.bank_id, ref.object_id)
            if node is None or node.ref != ref or revisions.get(identity, ref.revision) != ref.revision:
                return LineageResult(None, "lineage_unavailable")
            revisions[identity] = ref.revision
            if node.synthetic:
                return LineageResult(None, "lineage_unavailable")
            if not node.parents:
                if not node.origin_group or not node.origin_group.strip():
                    return LineageResult(None, "lineage_unavailable")
                groups.add(node.origin_group)
            active.add(ref)
            stack.append([ref, iter(node.parents), 0])
            height = -1

        while stack:
            frame = stack[-1]
            frame[2] = max(frame[2], height + 1)
            parent = next(frame[1], None)
            if parent is not None:
                edge_count += 1
                if edge_count > max_edges:
                    return LineageResult(None, "budget_exhausted")
                ref = parent
                break
            done, _, height = stack.pop()
            active.remove(done)
            completed[done] = height
        else:
            break
    if not recheck_snapshot():
        return LineageResult(None, "lineage_unavailable")
    return LineageResult(frozenset(groups))
