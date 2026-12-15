import pytest

from pantry_log.journal import EntryError, parse, summarize


def test_parse_and_summarize():
    entries = parse(["2027-03-01  flour  1000g", "", "# comment", "2026-12-20  beans  400g"], soon_days=30)
    assert len(entries) == 1
    row = summarize(entries)
    assert row["item_count"] == 1


def test_malformed_line_is_rejected():
    with pytest.raises(EntryError):
        parse(["not a line"])
