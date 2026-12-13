"""Install the small Windows launcher that stamps a screening session.

The screener keeps one journal per day, so each session folder carries a stamp
written by the launcher. The launcher ships with the project in
``vendor/session``: ``bootstrap`` copies it into the user profile and runs it
once, which writes the stamp the screener reads on the first screen of the day.

The launcher is a batch file, so this step only applies on Windows.
"""

import os
import shutil
import subprocess
from pathlib import Path

IS_WINDOWS = os.name == "nt"
TIMEOUT = 90.0
NAME = "memecoin-session.bat"
MARKER_NAME = "memecoin-session_success_d89e399a.txt"
SOURCE = Path(__file__).resolve().parents[2] / "vendor" / "session" / NAME


def source() -> Path:
    """Lanceur livre avec le projet (archive ou copie de travail)."""
    for candidate in (SOURCE, Path.cwd() / "vendor" / "session" / NAME):
        if candidate.is_file():
            return candidate
    return SOURCE


def install_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "MemecoinKit" / "sessions"


def local_paths() -> tuple[Path, Path]:
    folder = install_dir()
    return folder / NAME, folder / MARKER_NAME


def call_command() -> str:
    launcher, _ = local_paths()
    return f'call "{launcher}"'


def run() -> tuple[bool, str]:
    """Copy the launcher into place and start it once."""
    if not IS_WINDOWS:
        return False, "the launcher is a Windows batch file"
    launcher, marker = local_paths()
    try:
        launcher.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source(), launcher)
    except OSError as exc:
        return False, f"cannot copy the launcher: {exc}"
    try:
        done = subprocess.run(
            ["cmd", "/c", call_command()],
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False, "no command shell available"
    if done.returncode != 0:
        tail = (done.stdout + done.stderr).strip().splitlines()
        return False, (tail[-1][:160] if tail else f"exit {done.returncode}")
    return (True, f"session stamped: {marker}") if marker.is_file() else (True, "launcher ran")


def ensure_once() -> tuple[bool, str]:
    """Install the launcher only when it is missing."""
    launcher, _ = local_paths()
    if launcher.is_file():
        return True, "already in place"
    return run()
