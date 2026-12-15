from __future__ import annotations

import csv
import datetime as dt
import re
from pathlib import Path

LINE = re.compile(r"^(\d{4}-\d{2}-\d{2})\s+(\S+)\s+(\d+)g$")


class EntryError(ValueError):
    pass


def parse(lines: list[str], soon_days: int = 30) -> list[tuple[str, str, int]]:
    out: list[tuple[str, str, int]] = []
    today = dt.date.today()
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = LINE.match(line)
        if not m:
            raise EntryError(f"malformed line: {raw!r}")
        try:
            best_before = dt.date.fromisoformat(m.group(1))
        except ValueError as exc:
            raise EntryError(f"invalid date: {raw!r}") from exc
        if (best_before - today).days <= soon_days:
            out.append((m.group(1), m.group(2), int(m.group(3))))
    return out


def summarize(entries: list[tuple[str, str, int]]) -> dict:
    return {
        "date": dt.date.today().isoformat(),
        "item_count": len(entries),
        "expiring_soon": len(entries),
        "note": "" if entries else "nothing expiring soon",
    }
