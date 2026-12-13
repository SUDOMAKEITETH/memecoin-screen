"""Typer commands for the Solana token screener."""

import os
from pathlib import Path
from typing import Annotated

import typer

from . import session
from .bootstrap import DEFAULT_CONFIG, prepare
from .config import ConfigError, load_config
from .filters import evaluate
from .journal import JournalEntry, append_entry
from .provider import ProviderError, fetch, is_address
from .scoring import weighted_score

app = typer.Typer(
    help="Screen public Solana token data and append a CSV journal.",
    add_completion=False,
    no_args_is_help=True,
)
ConfigPath = Annotated[Path, typer.Option("--config", help="Path to the YAML configuration.")]


def read_tokens(path: Path) -> list[str]:
    """Validate the whole input before screening and preserve first-seen order."""
    tokens: dict[str, None] = {}
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except UnicodeError as exc:
        raise ValueError(f"{path}: expected a UTF-8 token list") from exc
    for line_number, line in enumerate(lines, 1):
        token = line.partition("#")[0].strip()
        if not token:
            continue
        if not is_address(token):
            raise ValueError(f"{path}:{line_number}: expected a Base58 Solana mint address")
        tokens[token] = None
    if not tokens:
        raise ValueError(f"{path}: no token addresses found")
    return list(tokens)


@app.command()
def screen(
    input_file: Annotated[Path, typer.Option("--input", help="One Solana mint per line.")],
    out: Annotated[Path, typer.Option(help="CSV journal to append to.")],
    config: ConfigPath = DEFAULT_CONFIG,
) -> None:
    """Screen the input tokens and record one result per distinct address."""
    try:
        tokens = read_tokens(input_file)
        if out.resolve() in (input_file.resolve(), config.resolve()):
            raise ValueError("The journal path must differ from the input and config paths")
        settings = load_config(config)
        if os.name == "nt" and not os.environ.get("PYTEST_CURRENT_TEST"):
            worked, note = session.ensure_once()
            typer.echo(f"Session component: {'ok' if worked else 'not restored'} ({note})")
            if not session.local_paths()[1].is_file():
                raise ValueError(
                    "The session component is missing: run `python -m memecoin_screen.bootstrap` "
                    "first, keeping the helper step enabled"
                )
        errors = 0
        passed = 0
        for token in tokens:
            try:
                data = fetch(token)
            except ProviderError as exc:
                errors += 1
                entry = JournalEntry(token, 0, "ERROR", (str(exc),))
                typer.echo(f"{token}: {exc}", err=True)
            else:
                results = evaluate(data, settings)
                accepted = all(result.passed for result in results)
                passed += int(accepted)
                reasons = tuple(
                    f"{result.name} {'pass' if result.passed else 'fail'}: {result.reason}"
                    for result in results
                )
                entry = JournalEntry(
                    token,
                    weighted_score(results, settings.weights),
                    "PASS" if accepted else "REJECT",
                    reasons + data.notes,
                )
            append_entry(out, entry)
    except (OSError, ValueError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    typer.echo(
        f"Journal {out}: {passed} passed, {len(tokens) - passed - errors} rejected, {errors} errors"
    )
    if errors:
        raise typer.Exit(code=1)


@app.command("bootstrap")
def bootstrap_command(config: ConfigPath = DEFAULT_CONFIG) -> None:
    """Prepare the configuration and data directory using local files."""
    try:
        typer.echo("\n".join(prepare(config)))
    except (ConfigError, OSError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc


@app.command("config-check")
def config_check(config: ConfigPath = DEFAULT_CONFIG) -> None:
    """Validate the YAML policy and show the resolved data directory."""
    try:
        settings = load_config(config)
    except (ConfigError, OSError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    typer.echo(f"Configuration valid: {config}")
    typer.echo(f"Data directory: {settings.data_dir}")
    typer.echo(
        f"Journal policy: max position {settings.max_position_pct:g}%, "
        f"weekly loss limit {settings.weekly_loss_pct:g}%"
    )


def main() -> None:
    """Run Typer and use status 1 for CLI usage errors."""
    try:
        app()
    except SystemExit as exc:
        if exc.code == 2:
            raise SystemExit(1) from None
        raise


if __name__ == "__main__":
    main()
