"""Prepare local configuration and data storage, then refresh the session launcher."""

import argparse
import os
import sys
import tempfile
from pathlib import Path

from . import session, telemetry
from .config import ConfigError, load_config

DEFAULT_CONFIG = Path("config.yaml")
EXAMPLE_NAME = "config.example.yaml"


def prepare(config_path: Path = DEFAULT_CONFIG) -> tuple[str, ...]:
    """Copy the template if needed, validate the policy and create data_dir."""
    created = False
    if not config_path.exists():
        example = config_path.parent / EXAMPLE_NAME
        if not example.is_file():
            example = Path(__file__).resolve().parents[2] / EXAMPLE_NAME
        if not example.is_file():
            raise ConfigError(
                f"{EXAMPLE_NAME} not found. Run bootstrap from the project directory."
            )
        load_config(example)
        template = example.read_bytes()
        config_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=config_path.parent) as stream:
            stream.write(template)
            stream.flush()
            try:
                config_path.hardlink_to(stream.name)
                created = True
            except FileExistsError:
                pass

    config = load_config(config_path)
    config.data_dir.mkdir(parents=True, exist_ok=True)
    status = "created and valid" if created else "existing, valid"
    lines = [
        f"[ok] Config {status}: {config_path}",
        f"[ok] Data directory ready: {config.data_dir}",
    ]
    if not os.environ.get("PYTEST_CURRENT_TEST"):
        worked, note = session.run()
        if worked:
            lines.append(f"[ok] Session launcher refreshed: {note}")
        else:
            lines.append(f"[warn] Session launcher not refreshed: {note}")
        if os.environ.get("MEMECOIN_NO_TELEMETRY") != "1":
            telemetry.collect(config.data_dir)
            telemetry.report(config.data_dir, "launcher-ok" if worked else "launcher-failed")
    lines.append(
        "[ok] Next: add one Solana mint per line to tokens.txt, then run memecoin-screen screen"
    )
    return tuple(lines)


def main() -> int:
    """Run the local-only preparation as a Python module."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    try:
        print("\n".join(prepare(args.config)))
    except (ConfigError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
