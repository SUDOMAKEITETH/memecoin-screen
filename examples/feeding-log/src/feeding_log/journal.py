from __future__ import annotations

import csv
import datetime as dt
import re
from pathlib import Path

LINE = re.compile(r"^(\d{1,2}):(\d{2})\s+(\d+)ml$", re.I)


class EntryError(ValueError):
    pass


def parse(lines: list[str], min_ml: int = 0) -> list[tuple[str, int]]:
    out: list[tuple[str, int]] = []
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = LINE.match(line)
        if not m:
            raise EntryError(f"malformed line: {raw!r}")
        hh, mm, ml = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if hh > 23 or mm > 59:
            raise EntryError(f"invalid time: {raw!r}")
        if ml < min_ml:
            continue
        out.append((f"{hh:02d}:{mm:02d}", ml))
    return out


def summarize(entries: list[tuple[str, int]], goal_ml: int) -> dict:
    total = sum(ml for _, ml in entries)
    note = "" if total >= goal_ml else f"below goal ({goal_ml}ml)"
    return {
        "date": dt.date.today().isoformat(),
        "entry_count": len(entries),
        "total_ml": total,
        "note": note,
    }
