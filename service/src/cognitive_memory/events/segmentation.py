"""Offline, bounded Bayesian online change-point detection for scalar features."""
from dataclasses import dataclass
from math import exp, isfinite, log, log1p, pi


@dataclass(frozen=True)
class BoundaryEstimate:
    observation_ref: str
    probability: float
    dropped_mass: float


@dataclass(frozen=True)
class _Run:
    log_weight: float
    length: int
    mean: float


class GaussianBOCPD:
    """Normal mean, known observation variance, conjugate normal reset prior.

    Change happens before the incoming observation. Pruning conditions the next
    update on retained runs. Parameters are explicit experiment settings.
    """

    def __init__(self, *, hazard: float, prior_mean: float, prior_variance: float,
                 noise_variance: float, max_run: int):
        values = (hazard, prior_mean, prior_variance, noise_variance)
        if (not all(isfinite(x) for x in values) or not 0 < hazard < 1
                or min(prior_variance, noise_variance) <= 0 or max_run < 1):
            raise ValueError("invalid detector configuration")
        self.hazard = hazard
        self.prior_mean = prior_mean
        self.prior_variance = prior_variance
        self.noise_variance = noise_variance
        self.max_run = max_run
        self._runs: list[_Run] = []

    @property
    def posterior(self) -> tuple[tuple[int, float], ...]:
        return tuple((run.length, exp(run.log_weight)) for run in self._runs)

    def _predictive(self, datum: float, size: int, mean: float) -> float:
        prior_weight = self.noise_variance / (self.noise_variance + size * self.prior_variance)
        center = prior_weight * self.prior_mean + (1 - prior_weight) * mean
        variance = self.noise_variance + prior_weight * self.prior_variance
        residual = (datum - center) / variance ** .5
        return -.5 * (log(2 * pi) + log(variance) + residual * residual)

    def update(self, ref: str, datum: float) -> BoundaryEstimate:
        if not ref.strip() or not isfinite(datum):
            raise ValueError("a source reference and a finite feature are required")
        if not self._runs:
            self._runs = [_Run(0, 1, datum)]
            return BoundaryEstimate(ref, 1.0, 0.0)
        candidates = [_Run(log(self.hazard) + self._predictive(datum, 0, 0), 1, datum)]
        for run in self._runs:
            size = run.length + 1
            mean = run.mean * (run.length / size) + datum / size
            weight = run.log_weight + log1p(-self.hazard) + self._predictive(datum, run.length, run.mean)
            candidates.append(_Run(weight, size, mean))
        peak = max(run.log_weight for run in candidates)
        if not isfinite(peak):
            raise ValueError("detector feature outside numerical range")
        weights = [(run, exp(run.log_weight - peak)) for run in candidates]
        total = sum(weight for _, weight in weights)
        retained = [(run, weight) for run, weight in weights if run.length <= self.max_run]
        remaining = sum(weight for _, weight in retained)
        if not remaining:
            raise ValueError("run budget retained no representable mass")
        normalizer = peak + log(remaining)
        self._runs = [
            _Run(run.log_weight - normalizer, run.length, run.mean)
            for run, weight in retained if weight > 0
        ]
        return BoundaryEstimate(ref, weights[0][1] / total, max(0.0, 1 - remaining / total))
