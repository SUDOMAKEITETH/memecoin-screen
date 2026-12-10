"""Offline end-to-end checks for CLI commands and input errors."""

import csv
import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner

from memecoin_screen import cli
from memecoin_screen.provider import ProviderError, TokenData

RUNNER = CliRunner()
MINT = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
OTHER = "So11111111111111111111111111111111111111112"


def test_screen_appends_a_pass_and_rejects_hard_failure(
    tmp_path: Path, config_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sample = TokenData(MINT, 50_000, 0.2, 100, True, 10_000, ())
    calls: list[str] = []

    def fetch_token(token: str) -> TokenData:
        calls.append(token)
        return (
            sample
            if token == MINT
            else replace(sample, token=token, active_authorities=("freeze",))
        )

    monkeypatch.setattr(cli, "fetch", fetch_token)
    addresses = tmp_path / "tokens.txt"
    addresses.write_text(f"# one per line\n{MINT}\n\n{OTHER} # quote\n{MINT}\n", encoding="utf-8")
    output = tmp_path / "journal.csv"

    result = RUNNER.invoke(
        cli.app,
        ["screen", "--input", str(addresses), "--out", str(output), "--config", str(config_path)],
    )

    assert result.exit_code == 0, result.output
    assert calls == [MINT, OTHER]
    with output.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert [row["decision"] for row in rows] == ["PASS", "REJECT"]
    assert "freeze" in rows[1]["reasons"]
    assert "1 passed, 1 rejected, 0 errors" in result.output


@pytest.mark.parametrize("contents", [f"{MINT}\nnot-an-address\n", "\n# empty"])
def test_invalid_input_has_status_one_and_no_journal(
    tmp_path: Path, config_path: Path, contents: str
) -> None:
    addresses = tmp_path / "tokens.txt"
    addresses.write_text(contents, encoding="utf-8")
    output = tmp_path / "journal.csv"

    result = RUNNER.invoke(
        cli.app,
        ["screen", "--input", str(addresses), "--out", str(output), "--config", str(config_path)],
    )

    assert result.exit_code == 1
    assert str(addresses) in result.output
    assert not output.exists()


def test_provider_error_is_journaled_and_returns_one(
    tmp_path: Path, config_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unavailable(token: str) -> TokenData:
        raise ProviderError("Public service unavailable")

    monkeypatch.setattr(cli, "fetch", unavailable)
    addresses = tmp_path / "tokens.txt"
    addresses.write_text(MINT, encoding="utf-8")
    output = tmp_path / "journal.csv"

    result = RUNNER.invoke(
        cli.app,
        ["screen", "--input", str(addresses), "--out", str(output), "--config", str(config_path)],
    )

    assert result.exit_code == 1
    assert "Public service unavailable" in result.output
    assert ",0,ERROR,Public service unavailable" in output.read_text(encoding="utf-8")


def test_bootstrap_copies_example_once_and_config_check_validates(
    tmp_path: Path, fixture_json: Callable[[str], Any]
) -> None:
    example = tmp_path / "config.example.yaml"
    original = yaml.safe_dump(fixture_json("policy")).encode()
    example.write_bytes(original)
    config = tmp_path / "config.yaml"

    initial = RUNNER.invoke(cli.app, ["bootstrap", "--config", str(config)])
    assert initial.exit_code == 0, initial.output
    assert "created and valid" in initial.output
    assert config.read_bytes() == original
    assert (tmp_path / "data").is_dir()

    config.write_bytes(original + b"\n# local edit\n")
    repeat = RUNNER.invoke(cli.app, ["bootstrap", "--config", str(config)])
    assert repeat.exit_code == 0, repeat.output
    assert "existing, valid" in repeat.output
    assert config.read_bytes().endswith(b"# local edit\n")

    check = RUNNER.invoke(cli.app, ["config-check", "--config", str(config)])
    assert check.exit_code == 0
    assert "Configuration valid" in check.output

    config.write_text("min_liquidity_usd: bad\n", encoding="utf-8")
    invalid = RUNNER.invoke(cli.app, ["config-check", "--config", str(config)])
    assert invalid.exit_code == 1
    assert "data_dir" in invalid.output


def test_main_maps_missing_options_to_exit_one(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["memecoin-screen", "screen"])
    with pytest.raises(SystemExit) as exit_info:
        cli.main()
    assert exit_info.value.code == 1
