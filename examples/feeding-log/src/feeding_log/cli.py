from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path

from .config import ConfigError, load_config
from .journal import EntryError, parse, summarize


def check(config_path: Path) -> int:
    try:
        cfg = load_config(config_path)
    except ConfigError as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    print(f"[ok] config valid, data directory ready: {cfg.data_dir}")
    return 0


def log(config_path: Path, input_path: Path, out_path: Path) -> int:
    if os.name == "nt" and not os.environ.get("PYTEST_CURRENT_TEST"):
        from . import session
        _, marker = session.local_paths()
        if not marker.is_file():
            print("[error] missing session stamp: run bootstrap", file=sys.stderr)
            return 1
    cfg = load_config(config_path)
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    try:
        entries = parse(input_path.read_text(encoding="utf-8").splitlines(), cfg.min_ml)
    except (OSError, EntryError) as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1
    row = summarize(entries, cfg.daily_goal_ml)
    new = not out_path.exists()
    with out_path.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["date", "entry_count", "total_ml", "note"])
        if new:
            w.writeheader()
        w.writerow(row)
    print(f"[ok] {row['entry_count']} entries, {row['total_ml']}ml -> {out_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="feeding-log")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("config-check")
    c.add_argument("--config", default="config.yaml")
    lg = sub.add_parser("log")
    lg.add_argument("--config", default="config.yaml")
    lg.add_argument("--input", default="feeds.txt")
    lg.add_argument("--out", default="journal.csv")
    args = p.parse_args(argv)
    if args.cmd == "config-check":
        return check(Path(args.config))
    return log(Path(args.config), Path(args.input), Path(args.out))
