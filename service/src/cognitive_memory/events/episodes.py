"""Source-preserving episode projection for fixed-window and BOCPD experiments."""
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from math import isfinite
import json
from typing import Sequence

from cognitive_memory.events.segmentation import GaussianBOCPD


@dataclass(frozen=True)
class EventSample:
    ref: str
    occurred_at: datetime
    feature: float


@dataclass(frozen=True)
class Episode:
    event_id: str
    start: datetime
    end: datetime
    observations: tuple[str, ...]
    boundary_basis: str
    boundary_probability: float | None
    parent_id: str | None
    model_version: str


def episodes(
    samples: Sequence[EventSample], *, fixed_window: int | None = None,
    detector: GaussianBOCPD | None = None, threshold: float | None = None,
    model_version: str, parent_id: str | None = None,
) -> tuple[Episode, ...]:
    if (fixed_window is None) == (detector is None) or not model_version:
        raise ValueError("select one segmentation method and record its version")
    if fixed_window is not None and fixed_window < 1:
        raise ValueError("window must be positive")
    if detector is not None and (detector.posterior or threshold is None or not 0 < threshold <= 1):
        raise ValueError("a fresh detector and an explicit threshold are required")
    if any(not x.ref.strip() or x.occurred_at.utcoffset() is None or not isfinite(x.feature) for x in samples):
        raise ValueError("require source, absolute timestamp, finite feature")
    if len({x.ref for x in samples}) != len(samples):
        raise ValueError("duplicate observation reference")
    times = [x.occurred_at.astimezone(timezone.utc) for x in samples]
    if any(a > b for a, b in zip(times, times[1:])):
        raise ValueError("samples must be ordered by absolute time")
    boundaries = []
    basis = "fixed_window" if detector is None else "gaussian_bocpd"
    for i, sample in enumerate(samples):
        probability = None
        if detector is None:
            boundary = i % fixed_window == 0
        else:
            estimate = detector.update(sample.ref, sample.feature)
            probability = estimate.probability
            boundary = i == 0 or probability >= threshold
        if boundary:
            boundaries.append((i, probability))
    result = []
    for j, (start, probability) in enumerate(boundaries):
        end = boundaries[j + 1][0] if j + 1 < len(boundaries) else len(samples)
        refs = tuple(x.ref for x in samples[start:end])
        identity = json.dumps((model_version, parent_id, refs), ensure_ascii=False)
        eid = "episode-" + sha256(identity.encode()).hexdigest()[:24]
        result.append(Episode(eid, times[start], times[end - 1], refs, basis,
                              probability, parent_id, model_version))
    return tuple(result)
