"""Evaluate the five hard risk checks with a reason for each outcome."""

from dataclasses import dataclass

from .config import Config
from .provider import TokenData


@dataclass(frozen=True, slots=True)
class FilterResult:
    """A hard pass/fail result and a bounded quality value for ranking."""

    name: str
    passed: bool
    reason: str
    quality: float = 0.0


def liquidity(data: TokenData, config: Config) -> FilterResult:
    """Require the deepest indexed pool to meet the USD liquidity floor."""
    value, minimum = data.liquidity_usd, config.min_liquidity_usd
    if value is None:
        return FilterResult("liquidity", False, "Pool liquidity is unavailable")
    passed = value >= minimum
    comparison = "meets" if passed else "is below"
    return FilterResult(
        "liquidity",
        passed,
        f"${value:,.2f} liquidity {comparison} the ${minimum:,.2f} minimum",
        min(value / minimum / 2, 1.0) if passed else 0.0,
    )


def top_holders(data: TokenData, config: Config) -> FilterResult:
    """Reject missing data or excessive concentration among ten owners."""
    share, maximum = data.top10_share, config.max_top10_share
    if share is None:
        return FilterResult("holders", False, "Top-10 holder share could not be verified")
    passed = share <= maximum
    comparison = "is within" if passed else "exceeds"
    return FilterResult(
        "holders",
        passed,
        f"Top-10 holder share {share:.2%} {comparison} the {maximum:.2%} limit",
        1.0 - share if passed else 0.0,
    )


def deployer_age(data: TokenData, config: Config) -> FilterResult:
    """Require evidence of creator wallet activity at least this old."""
    age, minimum = data.deployer_age_hours, config.min_deployer_age_hours
    if age is None:
        return FilterResult("deployer", False, "Deployer activity age is unavailable")
    if age < minimum:
        return FilterResult(
            "deployer", False, f"Only {age:.1f} h of deployer activity verified; need {minimum:g} h"
        )
    return FilterResult(
        "deployer", True, f"At least {age:.1f} h of deployer activity", min(age / minimum / 2, 1.0)
    )


def social_volume(data: TokenData, config: Config) -> FilterResult:
    """Require an indexed social link and plausible 24-hour pool volume."""
    if not data.has_social:
        return FilterResult("activity", False, "No social link reported for the token")
    volume, depth = data.volume_24h_usd, data.liquidity_usd
    if volume is None or depth is None or depth <= 0:
        return FilterResult(
            "activity", False, "24-hour volume or positive liquidity is unavailable"
        )
    if volume < config.min_volume_24h_usd:
        return FilterResult(
            "activity",
            False,
            f"24-hour volume ${volume:,.2f} is below ${config.min_volume_24h_usd:,.2f}",
        )
    ratio = volume / depth
    if ratio > config.max_volume_liquidity_ratio:
        return FilterResult(
            "activity",
            False,
            f"24-hour volume/liquidity {ratio:.1f}x exceeds {config.max_volume_liquidity_ratio:g}x",
        )
    return FilterResult(
        "activity",
        True,
        f"Social link listed and 24-hour volume/liquidity {ratio:.1f}x",
        min(volume / config.min_volume_24h_usd / 2, 1.0),
    )


def mint_freeze_authority(data: TokenData) -> FilterResult:
    """Require both mint and freeze authorities to be absent on-chain."""
    active = data.active_authorities
    if active is None:
        return FilterResult(
            "authorities", False, "Mint and freeze authorities could not be verified"
        )
    if active:
        return FilterResult("authorities", False, "Authority still active: " + ", ".join(active))
    return FilterResult("authorities", True, "Mint and freeze authorities are absent", 1.0)


def evaluate(data: TokenData, config: Config) -> tuple[FilterResult, ...]:
    """Return all checks, including any failures alongside passing checks."""
    return (
        liquidity(data, config),
        top_holders(data, config),
        deployer_age(data, config),
        social_volume(data, config),
        mint_freeze_authority(data),
    )
