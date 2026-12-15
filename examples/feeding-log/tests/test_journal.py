import pytest

from feeding_log.journal import EntryError, parse, summarize


def test_parse_and_summarize():
    entries = parse(["08:10 90ml", "", "# comment", "11:40 80ml"], min_ml=40)
    assert entries == [("08:10", 90), ("11:40", 80)]
    row = summarize(entries, goal_ml=700)
    assert row["entry_count"] == 2
    assert row["total_ml"] == 170
    assert "below goal" in row["note"]


def test_malformed_line_is_rejected():
    with pytest.raises(EntryError):
        parse(["not a line"])
