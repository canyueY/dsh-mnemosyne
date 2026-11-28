"""Candidate-only change review using the CCA-2 BOCPD posterior."""
from dataclasses import dataclass
from math import isfinite
from typing import Literal

from cognitive_memory.events.segmentation import GaussianBOCPD


@dataclass(frozen=True)
class ChangeReview:
    source_ref: str
    trigger_ref: str
    probability: float
    dropped_mass: float
    classification: Literal["pending", "sustained", "temporary", "context_switch"]
    kind: str = "hypothesis"


class ChangeMonitor:
    """Compare boundary evidence to an explicit, frozen reference regime.

    Sustained means k consecutive observations away from the reference after
    a candidate boundary. It does not infer a cause or update the reference.
    """

    def __init__(self, detector: GaussianBOCPD, *, reference: float, distance: float,
                 threshold: float, sustained_count: int):
        if (not isfinite(reference) or not isfinite(distance) or distance <= 0
                or not 0 < threshold <= 1 or sustained_count < 1 or detector.posterior):
            raise ValueError("invalid change monitor policy")
        self.detector = detector
        self.reference = reference
        self.distance = distance
        self.threshold = threshold
        self.sustained_count = sustained_count
        self._pending: tuple[str, float, float] | None = None
        self._outside = 0
        self._reported = False

    def update(self, ref: str, value: float, *, context_switched: bool = False) -> ChangeReview | None:
        first = not self.detector.posterior
        boundary = self.detector.update(ref, value)
        if context_switched:
            # The context boundary is provided by the caller, not discovered.
            # Keep no pending claim across explicitly distinct contexts.
            self._pending = None
            self._outside = 0
            self._reported = False
            return ChangeReview(ref, ref, boundary.probability, boundary.dropped_mass, "context_switch")
        if first:
            return None
        outside = abs(value - self.reference) >= self.distance
        if not outside:
            if self._pending is None:
                return None
            trigger, probability, dropped = self._pending
            status = None if self._reported else "temporary"
            self._pending = None
            self._outside = 0
            self._reported = False
            return ChangeReview(ref, trigger, probability, dropped, status) if status else None
        if self._pending is None:
            if boundary.probability < self.threshold:
                return None
            self._pending = ref, boundary.probability, boundary.dropped_mass
        self._outside += 1
        trigger, probability, dropped = self._pending
        if self._reported:
            return None
        if self._outside >= self.sustained_count:
            self._reported = True
            return ChangeReview(ref, trigger, probability, dropped, "sustained")
        if self._outside == 1:
            return ChangeReview(ref, trigger, probability, dropped, "pending")
        return None
