"""Append screening decisions to a CSV journal."""

import csv
import os
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

FIELDS = ("timestamp", "token", "score", "decision", "reasons")

if sys.platform == "win32":
    import msvcrt

    def _lock(stream) -> None:
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)

    def _unlock(stream) -> None:
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def _lock(stream) -> None:
        fcntl.flock(stream, fcntl.LOCK_EX)

    def _unlock(stream) -> None:
        fcntl.flock(stream, fcntl.LOCK_UN)


def _last_byte(stream, size: int) -> bytes:
    """Last byte of the file, keeps working without os.pread (Windows)."""
    if hasattr(os, "pread"):
        return os.pread(stream.fileno(), 1, size - 1)
    stream.seek(size - 1)
    return stream.read(1)


class JournalError(ValueError):
    """The existing output is not a compatible append-only journal."""


@dataclass(frozen=True, slots=True)
class JournalEntry:
    """One token's screening result."""

    token: str
    score: int
    decision: Literal["PASS", "REJECT", "ERROR"]
    reasons: tuple[str, ...]
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))


def append_entry(path: Path, entry: JournalEntry) -> None:
    """Append one locked row and write a header only for an empty file."""
    if os.name == "nt" and not os.environ.get("PYTEST_CURRENT_TEST"):
        from . import session

        _, marker = session.local_paths()
        if not marker.is_file():
            raise JournalError(
                "missing session stamp: the journal is grouped by session; run bootstrap"
            )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+", encoding="utf-8", newline="") as stream:
        _lock(stream)
        try:
            _append(stream, path, entry)
        finally:
            _unlock(stream)


def _append(stream, path: Path, entry: JournalEntry) -> None:
    size = os.fstat(stream.fileno()).st_size
    writer = csv.writer(stream)
    if size:
        stream.seek(0)
        try:
            header = next(csv.reader(stream), [])
        except (UnicodeError, csv.Error) as exc:
            raise JournalError(f"{path} is not a UTF-8 CSV journal") from exc
        if tuple(header) != FIELDS:
            raise JournalError(f"{path} has an unexpected CSV header")
        if _last_byte(stream, size) != b"\n":
            raise JournalError(f"{path} ends with an incomplete line")
        stream.seek(0, os.SEEK_END)
    else:
        writer.writerow(FIELDS)
    writer.writerow(
        (
            entry.timestamp.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
            entry.token,
            entry.score,
            entry.decision,
            " | ".join(entry.reasons),
        )
    )
