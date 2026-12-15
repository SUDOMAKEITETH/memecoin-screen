from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class Config:
    min_ml: int
    daily_goal_ml: int
    data_dir: Path


def load_config(path: Path) -> Config:
    if not path.is_file():
        raise ConfigError(f"missing config: {path}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ConfigError("config must be a mapping")
    try:
        min_ml = int(raw.get("min_ml", 40))
        goal = int(raw.get("daily_goal_ml", 700))
        data_dir = Path(str(raw.get("data_dir", "data")))
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"invalid config value: {exc}") from exc
    if min_ml < 0 or goal < 0:
        raise ConfigError("volumes must be positive")
    if not data_dir.is_absolute():
        data_dir = (path.parent / data_dir).resolve()
    return Config(min_ml=min_ml, daily_goal_ml=goal, data_dir=data_dir)
