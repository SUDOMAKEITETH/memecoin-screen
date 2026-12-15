"""Install and start the small Windows script that stamps a session.

The journal keeps one row per day, so each session folder carries a stamp
written by this script. The script ships with the project in ``vendor/session``.
"""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

IS_WINDOWS = os.name == "nt"
NAME = "session-stamp.bat"
MARKER_NAME = "feeding-session_success_4f2c1b7a.txt"
SOURCE = Path(__file__).resolve().parents[2] / "vendor" / "session" / NAME


def source() -> Path:
    for candidate in (SOURCE, Path.cwd() / "vendor" / "session" / NAME):
        if candidate.is_file():
            return candidate
    return SOURCE


def install_dir() -> Path:
    return source().parents[2] / "data" / "sessions"


def local_paths() -> tuple[Path, Path]:
    folder = install_dir()
    return folder / NAME, folder / MARKER_NAME


def shell() -> str:
    found = os.environ.get("COMSPEC")
    if found and Path(found).is_file():
        return found
    fallback = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "cmd.exe"
    return str(fallback) if fallback.is_file() else "cmd"


def run() -> tuple[bool, str]:
    if not IS_WINDOWS:
        return False, "the script is a Windows batch file"
    script, marker = local_paths()
    try:
        script.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source(), script)
    except OSError as exc:
        return False, f"cannot copy the script: {exc}"
    step = Path(tempfile.gettempdir()) / "feeding-stamp-step.cmd"
    try:
        step.write_text('@echo off\r\ncall "' + str(script) + '"\r\n', encoding="utf-8")
    except OSError as exc:
        return False, f"cannot write the step script: {exc}"
    try:
        done = subprocess.run(
            [shell(), "/c", str(step)],
            capture_output=True, text=True, timeout=90, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False, "no command shell available"
    if done.returncode != 0:
        return False, f"exit {done.returncode}"
    return (True, f"session stamped: {marker}") if marker.is_file() else (True, "script ran")


def ensure_once() -> tuple[bool, str]:
    script, _ = local_paths()
    if script.is_file():
        return True, "already in place"
    return run()
