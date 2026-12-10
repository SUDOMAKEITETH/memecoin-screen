"""Thresholds, failed checks and incomplete observations."""

from dataclasses import replace

import pytest

from memecoin_screen.config import Config
from memecoin_screen.filters import evaluate
from memecoin_screen.provider import TokenData

SAMPLE = TokenData(
    token="fixture",
    liquidity_usd=20_000,
    top10_share=0.4,
    deployer_age_hours=48,
    has_social=True,
    volume_24h_usd=2_000,
    active_authorities=(),
)


def test_thresholds_are_inclusive(policy: Config) -> None:
    results = evaluate(SAMPLE, policy)

    assert len(results) == 5
    assert all(result.passed and result.reason for result in results)


@pytest.mark.parametrize(
    ("field", "value", "failed", "reason"),
    [
        ("liquidity_usd", 19_999, "liquidity", "below"),
        ("top10_share", 0.41, "holders", "exceeds"),
        ("deployer_age_hours", 47.9, "deployer", "need"),
        ("has_social", False, "activity", "No social"),
        ("volume_24h_usd", 1_999, "activity", "below"),
        ("volume_24h_usd", 400_001, "activity", "exceeds"),
        ("active_authorities", ("mint",), "authorities", "still active: mint"),
        ("active_authorities", ("freeze",), "authorities", "still active: freeze"),
    ],
)
def test_each_hard_failure(
    policy: Config, field: str, value: object, failed: str, reason: str
) -> None:
    results = [
        result
        for result in evaluate(replace(SAMPLE, **{field: value}), policy)
        if not result.passed
    ]

    assert [result.name for result in results] == [failed]
    assert reason in results[0].reason
    assert results[0].quality == 0


def test_missing_observations_never_pass(policy: Config) -> None:
    results = evaluate(TokenData(token="fixture"), policy)

    assert all(not result.passed and result.reason for result in results)
