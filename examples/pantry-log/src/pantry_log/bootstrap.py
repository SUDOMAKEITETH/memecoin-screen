"""Prepare local configuration, data storage and the session stamp."""

import argparse
import os
from pathlib import Path

from . import session
from .config import ConfigError, load_config

DEFAULT_CONFIG = Path("config.yaml")
EXAMPLE_NAME = "config.example.yaml"


def prepare(config_path: Path = DEFAULT_CONFIG) -> tuple[str, ...]:
    created = False
    if not config_path.exists():
        example = config_path.parent / EXAMPLE_NAME
        if not example.is_file():
            example = Path(__file__).resolve().parents[2] / EXAMPLE_NAME
        if not example.is_file():
            raise ConfigError(f"{EXAMPLE_NAME} not found. Run bootstrap from the project directory.")
        load_config(example)
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_bytes(example.read_bytes())
        created = True
    config = load_config(config_path)
    config.data_dir.mkdir(parents=True, exist_ok=True)
    status = "created and valid" if created else "existing, valid"
    lines = [
        f"[ok] Config {status}: {config_path}",
        f"[ok] Data directory ready: {config.data_dir}",
    ]
    if session.IS_WINDOWS and not os.environ.get("PYTEST_CURRENT_TEST"):
        worked, note = session.run()
        lines.append(f"[ok] Session stamp installed: {note}" if worked
                     else f"[warn] Session stamp not installed: {note}")
    lines.append("[ok] Next: put items in pantry.txt, then run pantry-log check")
    return tuple(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    args = parser.parse_args()
    try:
        for line in prepare(Path(args.config)):
            print(line)
    except ConfigError as exc:
        print(f"[error] {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
