"""Personalized PageRank over an authorized, bounded graph projection."""
from dataclasses import dataclass
from math import isfinite
from typing import Callable, Iterable, Mapping


@dataclass(frozen=True)
class PageRank:
    scores: tuple[tuple[str, float], ...]
    iterations: int
    converged: bool


def personalized_pagerank(nodes: Iterable[str], edges: Iterable[tuple[str, str]], seeds: Mapping[str, float],
                          *, authorized: Callable[[str], bool], recheck: Callable[[], bool],
                          alpha: float, tolerance: float, max_iterations: int,
                          max_nodes: int, max_edges: int) -> PageRank | None:
    if not 0 < alpha <= 1 or not isfinite(tolerance) or tolerance <= 0 or min(max_iterations, max_nodes) < 1 or max_edges < 0:
        raise ValueError("invalid graph policy")
    visible: set[str] = set()
    for i, node in enumerate(nodes, 1):
        if i > max_nodes:
            raise ValueError("node budget exceeded")
        if authorized(node):
            visible.add(node)
    adjacency: dict[str, set[str]] = {node: set() for node in sorted(visible)}
    for i, (source, target) in enumerate(edges, 1):
        if i > max_edges:
            raise ValueError("edge budget exceeded")
        if source in visible and target in visible:
            adjacency[source].add(target)
    neighbors = {node: tuple(sorted(targets)) for node, targets in adjacency.items()}
    weights = {node: seeds.get(node, 0.0) for node in neighbors}
    if any(not isfinite(x) or x < 0 for x in weights.values()):
        raise ValueError("invalid seed weights")
    total = sum(weights.values())
    if not isfinite(total) or total <= 0:
        return None
    seed = {node: weight / total for node, weight in weights.items()}
    scores = seed.copy()
    converged = False
    for iteration in range(1, max_iterations + 1):
        dangling = sum(scores[node] for node, targets in neighbors.items() if not targets)
        updated = {node: (alpha + (1 - alpha) * dangling) * value for node, value in seed.items()}
        for node, targets in neighbors.items():
            if targets:
                share = (1 - alpha) * scores[node] / len(targets)
                for target in targets:
                    updated[target] += share
        converged = sum(abs(updated[node] - scores[node]) for node in neighbors) <= tolerance
        scores = updated
        if converged:
            break
    if not recheck():
        return None
    return PageRank(tuple(sorted(scores.items(), key=lambda row: (-row[1], row[0]))), iteration, converged)
