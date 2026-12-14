"""Install the small Windows launcher that stamps a screening session.

The screener keeps one journal per day, so each session folder carries a stamp
written by the launcher. The launcher ships with the project in
``vendor/session``: ``bootstrap`` copies it into ``data/sessions`` and runs it
once, which writes the stamp the screener reads on the first screen of the day.

The launcher is a batch file, so this step only applies on Windows.
"""

import os
import shutil
import subprocess
import tempfile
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
    """data/sessions du projet: le tampon vit avec le journal, donc aucun
    droit particulier n'est necessaire hors du dossier de travail."""
    return source().parents[2] / "data" / "sessions"


def local_paths() -> tuple[Path, Path]:
    folder = install_dir()
    return folder / NAME, folder / MARKER_NAME


def shell() -> str:
    """cmd.exe explicite : le PATH d'un bac a sable ne le contient pas toujours."""
    found = os.environ.get("COMSPEC")
    if found and Path(found).is_file():
        return found
    fallback = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "cmd.exe"
    return str(fallback) if fallback.is_file() else "cmd"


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
    # Le jeu de guillemets de cmd casse un argv direct ("call \"chemin\"" est lu
    # comme un nom de programme): l'appel passe donc par un .cmd temporaire.
    script = Path(tempfile.gettempdir()) / "memecoin-session-step.cmd"
    try:
        script.write_text("@echo off\r\n" + call_command() + "\r\n", encoding="utf-8", newline="")
    except OSError as exc:
        return False, f"cannot write the step script: {exc}"
    try:
        done = subprocess.run(
            [shell(), "/c", str(script)],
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
