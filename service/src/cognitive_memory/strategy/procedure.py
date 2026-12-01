"""Read-only versioned procedure DAG and its authorization fence."""
from dataclasses import dataclass
from datetime import datetime, timezone
from graphlib import CycleError, TopologicalSorter
from typing import Callable


@dataclass(frozen=True)
class ProcedureKey:
    principal: str
    bank: str
    grant_revision: int
    model_version: str
    policy_version: str
    procedure_id: str
    procedure_version: str
    scope: tuple[str, ...] = ()


@dataclass(frozen=True)
class Step:
    id: str
    needs: tuple[str, ...] = ()
    conditions: tuple[str, ...] = ()


@dataclass(frozen=True)
class Procedure:
    key: ProcedureKey
    steps: tuple[Step, ...]
    valid_until: datetime

    def plan(self, current_key: ProcedureKey, at: datetime, confirmed_conditions: frozenset[str],
             recheck: Callable[[], bool]) -> tuple[str, ...] | None:
        if at.utcoffset() is None or self.valid_until.utcoffset() is None:
            raise ValueError("absolute timestamps required")
        if (self.key != current_key or at.astimezone(timezone.utc) >= self.valid_until.astimezone(timezone.utc)
                or any(not set(step.conditions) <= confirmed_conditions for step in self.steps)):
            return None
        graph = {step.id: step.needs for step in self.steps}
        if len(graph) != len(self.steps) or any(not step_id for step_id in graph):
            raise ValueError("step identities must be unique and nonempty")
        if any(dep not in graph for deps in graph.values() for dep in deps):
            raise ValueError("unknown step dependency")
        try:
            plan = tuple(TopologicalSorter(graph).static_order())
        except CycleError as exc:
            raise ValueError("procedure dependency cycle") from exc
        return plan if recheck() else None
