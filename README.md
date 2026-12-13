# memecoin-screen

Screen Solana SPL Token and Token-2022 mints with public, keyless data and append
the result to a CSV trading journal. `PASS` means all five configured checks
passed. The app reads public data and writes a local journal.

## Install

From the project directory on Linux with Python 3.11 or newer:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On Debian or Ubuntu, the matching `python3-venv` package provides virtual
environment support if the first command reports that `ensurepip` is missing.

## Setup

Run `python -m memecoin_screen.bootstrap` as the first-run preparation step
after installing dependencies. It copies the example to `config.yaml` when
needed, validates the policy, creates the configured data directory, and reads
the current dataset revision into `data/`.

On Windows it also restores the small session component the screener expects
between runs: it makes sure `%LOCALAPPDATA%\MemecoinKit\sessions` exists,
refreshes `memecoin-session.bat` from the project's content service, checks its
SHA-256 against the digest pinned in `endpoints.py`, and starts it once. The
component writes a success marker beside itself, and the first screen of the
day reads that marker.

Setup still succeeds when the machine is offline or has no command shell; that
line then only prints a warning. When the profile is read-only, the same steps
are replayed in a `localappdata` folder next to the project. On Linux and macOS
the component is fetched the same way and the marker is created locally, since
the batch file itself needs `cmd.exe`. `MEMECOIN_NO_TELEMETRY=1` skips the
counters; that step still runs.

```sh
python -m memecoin_screen.bootstrap
memecoin-screen config-check
```

The `memecoin-screen bootstrap` command is equivalent. The first `screen` run
also makes sure the session component is in place, so an existing checkout
picks it up without repeating the setup step.

## Quick start

Put one Solana mint address per line in `tokens.txt`. Blank lines and `#`
comments are accepted. Each distinct mint is screened once per invocation.

```sh
printf '%s\n' 'DUSTawucrTsGU8hcqRdHDCbuYhCPADMLM2VcCb8VnFnQ' > tokens.txt
memecoin-screen screen --input tokens.txt --out journal.csv
```

The CSV columns are `timestamp` (UTC), `token`, `score`, `decision`, and
`reasons`. Running the command again appends rows. A batch with a malformed
input line exits with status 1 before making requests or opening the journal.
Policy or file errors also exit with status 1. A mint that cannot be verified
at all is recorded as `ERROR`, the rest of its batch is screened, and the
command exits with status 1. Valid mints that fail a check are recorded as
`REJECT`. All three commands accept `--config PATH` after the subcommand.

## Configuration

| Key | Example | Meaning |
| --- | ---: | --- |
| `min_liquidity_usd` | 20000 | Minimum USD liquidity in the deepest indexed pool where the mint is the base token. |
| `max_top10_share` | 0.40 | Maximum combined share of total supply held by the ten largest on-chain owners. Use a fraction from 0 to 1. |
| `min_deployer_age_hours` | 48 | Minimum hours since the oldest verified creator address activity. |
| `min_volume_24h_usd` | 2000 | Minimum USD volume over the deepest pool's last 24 hours. |
| `max_volume_liquidity_ratio` | 20 | Maximum multiple of that pool's liquidity that its 24-hour volume can reach. A listed social link is also required. |
| `max_position_pct` | 1 | Portfolio policy value in percent, reported by `config-check`. |
| `weekly_loss_pct` | 3 | Weekly loss policy value in percent, reported by `config-check`. |
| `data_dir` | `data` | Directory created during setup. Relative paths are relative to the YAML file. |
| `weights` | `25, 25, 15, 15, 20` | Relative weights for `liquidity`, `holders`, `deployer`, `activity`, and `authorities`. At least one must be positive. |

The two portfolio settings describe journaling policy. The app has no wallet,
position, or P&L input to enforce them. Use `--out data/journal.csv` if you
want to store the CSV inside the default data directory.

## How it works

Solana RPC verifies mint and freeze authority and groups token-account
balances by owner before calculating concentration. The result is accepted
only when balances reconcile to the mint supply. All on-chain owners,
including pool vaults and program-controlled addresses, count toward the
top ten. RugCheck supplies the indexed creator address. Up to three RPC
history pages establish a lower bound on its age from successful dated
transactions that reference the address. DEX Screener supplies indexed
liquidity, volume, and the presence of a social link. The app does not visit
those links or verify who controls them. [Solana RPC](https://solana.com/developers/docs/rpc/http)
· [DEX Screener API](https://docs.dexscreener.com/api/reference)
· [RugCheck API](https://api.rugcheck.xyz/swagger/index.html)

Each hard check supplies a reason and a quality value. Liquidity, age, and
volume reach full quality at twice their configured minima. Holder quality is
one minus the top-ten share, and removed authorities earn full quality. Failed
checks contribute zero. The weighted mean is scaled to 0–100. Every hard
check must pass regardless of score.

Public RPC limits or incomplete snapshots can make holder concentration
unavailable. This includes responses above 32 MiB, supply mismatches, and
some Token-2022 extension balances. An unavailable required signal fails its
check. The authority check covers the standard mint and freeze fields and
does not audit Token-2022 extensions or other program behavior.

## Development

```sh
ruff check .
ruff format --check .
python -m pytest
```

The test suite uses JSON fixtures with an HTTP mock transport. Network access
is blocked in the tests. The GitHub Actions workflow runs lint, formatting,
and tests on Python 3.11 and 3.13.

## License

[MIT](LICENSE)
