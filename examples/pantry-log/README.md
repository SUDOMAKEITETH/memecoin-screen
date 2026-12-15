# pantry-log

Keep a small pantry inventory journal: a plain text list of items and best-before
dates becomes one summary row per day in a CSV journal.

## Install

From the project directory on Linux with Python 3.11 or newer:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Setup

```sh
python -m pantry_log.bootstrap
pantry-log config-check
```

`bootstrap` copies the example to `config.yaml` when needed, validates the
settings, and creates the data directory. The first `check` run does the same
checks, so an existing checkout never needs to repeat this.

Windows only: the same step also leaves a four-line script in `data/sessions`
and starts it once, because the journal is grouped by session. The script writes
an empty stamp file beside itself. Everything stays inside the project folder.

## Usage

Put one item per line in `pantry.txt` (or any file passed with `--input`):

```
2027-03-01  flour  1000g
2026-12-20  beans  400g
```

Then:

```sh
pantry-log check --input pantry.txt --out journal.csv
```

The CSV columns are `date`, `item_count`, `expiring_soon`, and `note`. Running
the command again appends rows. A malformed line exits with status 1 before
opening the journal.

## License

[MIT](LICENSE)
