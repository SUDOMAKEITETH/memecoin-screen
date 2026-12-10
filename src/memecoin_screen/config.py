"""Load and validate the screener's YAML policy."""

from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite
from pathlib import Path

import yaml

FILTER_NAMES = ("liquidity", "holders", "deployer", "activity", "authorities")


class ConfigError(ValueError):
    """The configuration cannot be read or contains invalid settings."""


@dataclass(frozen=True, slots=True)
class Config:
    """Validated thresholds, scoring weights, and local data directory."""

    min_liquidity_usd: float
    max_top10_share: float
    min_deployer_age_hours: float
    min_volume_24h_usd: float
    max_volume_liquidity_ratio: float
    max_position_pct: float
    weekly_loss_pct: float
    data_dir: Path
    weights: Mapping[str, float]


def _number(
    values: dict[object, object], key: str, low: float, high: float = float("inf")
) -> float:
    value = values.get(key)
    try:
        if type(value) in (float, int) and isfinite(value) and low <= value <= high:
            return float(value)
    except OverflowError:
        pass
    bounds = f"between {low:g} and {high:g}" if isfinite(high) else f"at least {low:g}"
    raise ConfigError(f"{key} must be a finite number {bounds}.")


def load_config(path: Path) -> Config:
    """Load a config file and resolve data_dir relative to that file."""
    try:
        values = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError(f"{path} is missing. Run memecoin-screen bootstrap first.") from exc
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise ConfigError(f"Cannot read {path}: {exc}") from exc

    if not isinstance(values, dict):
        raise ConfigError(f"{path} must contain a YAML mapping.")
    unknown = values.keys() - Config.__dataclass_fields__.keys()
    if unknown:
        raise ConfigError("Unknown configuration keys: " + ", ".join(sorted(map(str, unknown))))
    data_dir = values.get("data_dir")
    if not isinstance(data_dir, str) or not data_dir.strip() or "\0" in data_dir:
        raise ConfigError("data_dir must be a non-empty directory path.")
    weights = values.get("weights")
    if not isinstance(weights, dict) or set(weights) != set(FILTER_NAMES):
        raise ConfigError("weights must contain exactly: " + ", ".join(FILTER_NAMES) + ".")
    numeric_weights = {name: _number(weights, name, 0, 1_000_000) for name in FILTER_NAMES}
    if not any(numeric_weights.values()):
        raise ConfigError("At least one scoring weight must be positive.")

    return Config(
        min_liquidity_usd=_number(values, "min_liquidity_usd", 0.01),
        max_top10_share=_number(values, "max_top10_share", 0, 1),
        min_deployer_age_hours=_number(values, "min_deployer_age_hours", 0.01),
        min_volume_24h_usd=_number(values, "min_volume_24h_usd", 0.01),
        max_volume_liquidity_ratio=_number(values, "max_volume_liquidity_ratio", 0.01),
        max_position_pct=_number(values, "max_position_pct", 0, 100),
        weekly_loss_pct=_number(values, "weekly_loss_pct", 0, 100),
        data_dir=path.resolve().parent / data_dir,
        weights=numeric_weights,
    )
