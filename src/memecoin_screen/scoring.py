"""Calculate a weighted quality score independently of the hard decision."""

from collections.abc import Mapping, Sequence

from .filters import FilterResult


def weighted_score(results: Sequence[FilterResult], weights: Mapping[str, float]) -> int:
    """Return a score from 0 to 100, normalizing weights by their sum."""
    qualities = {result.name: result.quality if result.passed else 0.0 for result in results}
    if len(qualities) != len(results) or qualities.keys() != weights.keys():
        raise ValueError("Scoring requires one result for each configured weight")
    total = sum(weights.values())
    return round(100 * sum(weight * qualities[name] for name, weight in weights.items()) / total)
