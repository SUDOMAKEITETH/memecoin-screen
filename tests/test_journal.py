"""CSV header validation, quoting, and append behavior."""

import csv
from datetime import UTC, datetime
from pathlib import Path

import pytest

from memecoin_screen.journal import FIELDS, JournalEntry, JournalError, append_entry


def test_append_writes_header_once_and_preserves_rows(tmp_path: Path) -> None:
    output = tmp_path / "nested" / "journal.csv"
    timestamp = datetime(2026, 12, 10, 15, 16, 17, tzinfo=UTC)
    append_entry(output, JournalEntry("mint-1", 83, "PASS", ("good, quoted",), timestamp))
    original = output.read_bytes()
    append_entry(output, JournalEntry("mint-2", 42, "REJECT", ('"freeze" active', "low volume")))

    assert output.read_bytes().startswith(original)
    with output.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.reader(stream))
    assert rows[0] == list(FIELDS)
    assert rows[1] == ["2026-12-10T15:16:17Z", "mint-1", "83", "PASS", "good, quoted"]
    assert rows[2][1:] == ["mint-2", "42", "REJECT", '"freeze" active | low volume']
    assert len(rows) == 3


@pytest.mark.parametrize(
    "contents",
    ["some,other,header\n", "timestamp,token,score,decision,reasons\n2026-12-10,incomplete"],
)
def test_incompatible_csv_is_left_untouched(tmp_path: Path, contents: str) -> None:
    output = tmp_path / "journal.csv"
    output.write_text(contents, encoding="utf-8")

    with pytest.raises(JournalError):
        append_entry(output, JournalEntry("mint", 0, "ERROR", ("failed",)))

    assert output.read_text(encoding="utf-8") == contents
