"""Weight normalization, score boundaries and hard-filter failures."""

import pytest

from memecoin_screen.config import Config
from memecoin_screen.filters import FilterResult, evaluate
from memecoin_screen.provider import TokenData
from memecoin_screen.scoring import weighted_score


def test_weights_normalize_and_failures_contribute_zero() -> None:
    results = [
        FilterResult("first", True, "met", 0.5),
        FilterResult("second", True, "met", 1.0),
        FilterResult("third", False, "missed", 1.0),
    ]

    assert weighted_score(results, {"first": 2, "second": 3, "third": 5}) == 40


def test_score_at_limits(policy: Config) -> None:
    results = evaluate(TokenData(token="fixture"), policy)
    assert weighted_score(results, policy.weights) == 0
    perfect = [FilterResult(name, True, "met", 1.0) for name in policy.weights]
    assert weighted_score(perfect, policy.weights) == 100


def test_scoring_requires_a_matching_result_for_each_weight() -> None:
    with pytest.raises(ValueError, match="one result"):
        weighted_score([FilterResult("liquidity", True, "met")], {"holders": 1})
