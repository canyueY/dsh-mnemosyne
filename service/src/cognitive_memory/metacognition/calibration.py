"""Cohort-scoped calibration and grouped base-rate estimation, stdlib only."""
from bisect import bisect_left
from dataclasses import dataclass
from math import exp, isfinite, sqrt
from statistics import mean
from typing import Iterable


@dataclass(frozen=True)
class Cohort:
    task_family: str
    algorithm_version: str
    distribution: str
    target: str


@dataclass(frozen=True)
class LabeledPrediction:
    group: str
    logit: float
    correct: bool


def sigmoid(logit: float) -> float:
    if logit >= 0:
        return 1 / (1 + exp(-logit))
    value = exp(logit)
    return value / (1 + value)


def _sample(rows: Iterable[LabeledPrediction]) -> tuple[LabeledPrediction, ...]:
    rows = tuple(rows)
    if any(not row.group or not isfinite(row.logit) or type(row.correct) is not bool for row in rows):
        raise ValueError("invalid calibration row")
    if len({row.group for row in rows}) != len(rows):
        raise ValueError("supply one independent row per group")
    return rows


@dataclass(frozen=True)
class BetaPosterior:
    alpha: float
    beta: float
    independent_groups: int

    @property
    def probability(self) -> float:
        return self.alpha / (self.alpha + self.beta)

    @property
    def standard_deviation(self) -> float:
        return sqrt(self.probability * (1 - self.probability) / (self.alpha + self.beta + 1))


def beta_base_rate(rows: Iterable[LabeledPrediction], *, cohort: Cohort, requested: Cohort,
                   alpha: float, beta: float, min_groups: int) -> BetaPosterior | None:
    if min_groups < 1 or min(alpha, beta) <= 0 or not isfinite(alpha + beta):
        raise ValueError("invalid base-rate prior")
    if cohort != requested:
        return None
    observations = _sample(rows)
    if len(observations) < min_groups:
        return None
    successes = sum(item.correct for item in observations)
    return BetaPosterior(alpha + successes, beta + len(observations) - successes, len(observations))


@dataclass(frozen=True)
class Calibrator:
    cohort: Cohort
    groups: frozenset[str]
    method: str
    scale: float = 1
    thresholds: tuple[float, ...] = ()
    values: tuple[float, ...] = ()

    def predict(self, logit: float, *, requested: Cohort) -> float | None:
        if self.cohort != requested or not isfinite(logit):
            return None
        if self.method == "temperature":
            return sigmoid(logit * self.scale)
        return self.values[min(bisect_left(self.thresholds, logit), len(self.values)-1)]


def fit_temperature(rows: Iterable[LabeledPrediction], *, cohort: Cohort, min_groups: int,
                    min_scale: float, max_scale: float) -> Calibrator | None:
    """Bisection on the derivative of convex binary log loss in inverse temperature."""
    if min_groups < 1 or not 0 < min_scale < max_scale or not isfinite(max_scale):
        raise ValueError("invalid temperature bounds")
    observations = _sample(rows)
    if (len(observations) < min_groups or len({row.correct for row in observations}) < 2
            or not any(row.logit for row in observations)):
        return None
    lo, hi = min_scale, max_scale
    normalizer = max(abs(row.logit) for row in observations)
    for _ in range(64):
        mid = (lo + hi) / 2
        slope = sum((row.logit / normalizer) * (sigmoid(mid * row.logit) - row.correct) for row in observations)
        if slope > 0:
            hi = mid
        else:
            lo = mid
    return Calibrator(cohort, frozenset(r.group for r in observations), "temperature", (lo+hi)/2)


def fit_isotonic(rows: Iterable[LabeledPrediction], *, cohort: Cohort, min_groups: int) -> Calibrator | None:
    """PAV with tied scores aggregated first and clamped endpoints."""
    if min_groups < 1:
        raise ValueError("positive minimum required")
    observations = _sample(rows)
    if len(observations) < min_groups or len({row.correct for row in observations}) < 2:
        return None
    ties = {}
    for row in observations:
        success, count = ties.get(row.logit, (0, 0))
        ties[row.logit] = success + int(row.correct), count + 1
    blocks = []
    for score, (success, count) in sorted(ties.items()):
        blocks.append((score, success, count))
        while len(blocks) > 1:
            _, a, n = blocks[-2]
            endpoint, b, m = blocks[-1]
            if a*m <= b*n:
                break
            blocks[-2:] = [(endpoint, a+b, n+m)]
    return Calibrator(cohort, frozenset(r.group for r in observations), "isotonic",
                      thresholds=tuple(row[0] for row in blocks),
                      values=tuple(row[1]/row[2] for row in blocks))


def calibration_metrics(rows: Iterable[LabeledPrediction], *, cohort: Cohort, bins: int,
                        calibrator: Calibrator | None = None) -> dict | None:
    if bins < 1:
        raise ValueError("positive bin count required")
    observations = _sample(rows)
    if not observations or calibrator is not None and calibrator.cohort != cohort:
        return None
    if calibrator and calibrator.groups.intersection(row.group for row in observations):
        raise ValueError("evaluation group leaked into calibration")
    values = [(calibrator.predict(row.logit, requested=cohort) if calibrator else sigmoid(row.logit),
               row.correct) for row in observations]
    populations = [[] for _ in range(bins)]
    for p, outcome in values:
        populations[min(int(p*bins), bins-1)].append((p, outcome))
    ece = sum(len(group) * abs(mean(p for p,_ in group)-mean(y for _,y in group))
              for group in populations if group) / len(values)
    sorted_values = sorted(values, reverse=True)
    errors = 0
    curve = []
    for index, (p, outcome) in enumerate(sorted_values, 1):
        errors += not outcome
        if index == len(values) or sorted_values[index][0] != p:
            curve.append({"threshold": p, "coverage": index/len(values), "risk": errors/index})
    return {"n":len(values), "brier":mean((p-y)**2 for p,y in values), "ece":ece, "risk_coverage":curve}
