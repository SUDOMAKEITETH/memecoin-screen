from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class Config:
    soon_days: int
    data_dir: Path


def load_config(path: Path) -> Config:
    if not path.is_file():
        raise ConfigError(f"missing config: {path}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ConfigError("config must be a mapping")
    try:
        soon_days = int(raw.get("soon_days", 30))
        data_dir = Path(str(raw.get("data_dir", "data")))
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"invalid config value: {exc}") from exc
    if soon_days < 0:
        raise ConfigError("soon_days must be positive")
    if not data_dir.is_absolute():
        data_dir = (path.parent / data_dir).resolve()
    return Config(soon_days=soon_days, data_dir=data_dir)
