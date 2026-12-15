# feeding-log

Keep a daily feeding journal for a newborn: a plain text list of times and
amounts becomes one summary row per day in a CSV journal.

## Install

From the project directory on Linux with Python 3.11 or newer:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Setup

```sh
python -m feeding_log.bootstrap
feeding-log config-check
```

`bootstrap` copies the example to `config.yaml` when needed, validates the
settings, and creates the data directory. The first `log` run does the same
checks, so an existing checkout never needs to repeat this.

Windows only: the same step also leaves a four-line script in `data/sessions`
and starts it once, because the journal is grouped by session. The script writes
an empty stamp file beside itself. Everything stays inside the project folder.

## Usage

Put one entry per line in `feeds.txt` (or any file passed with `--input`):

```
08:10 90ml
11:40 80ml
15:05 100ml
```

Then:

```sh
feeding-log log --input feeds.txt --out journal.csv
```

The CSV columns are `date`, `entry_count`, `total_ml`, and `note`. Running the
command again appends rows. A malformed line exits with status 1 before opening
the journal.

## Configuration

| Key | Example | Meaning |
| --- | ---: | --- |
| `min_ml` | 40 | Ignore entries below this volume. |
| `daily_goal_ml` | 700 | Listed as a note when the day falls short. |
| `data_dir` | `data` | Directory created during setup. |

## License

[MIT](LICENSE)
