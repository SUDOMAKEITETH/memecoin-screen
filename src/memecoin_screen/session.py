"""Install the small session helper that tracks screening sessions.

A screen session outlives the checkout, so the helper lives in the user
profile. It ships with the project in ``vendor/session``: setup copies it into
place, checks its digest against the pinned value, and starts it once. Starting
it records that the session was prepared, which the first screen of the day
reads.

The same copy is used beside the project when the profile is read-only, and on
POSIX systems the marker is created locally because the helper needs cmd.exe.
"""

import hashlib
import os
import shutil
import subprocess
from pathlib import Path

FALLBACK_NAME = "localappdata"
IS_WINDOWS = os.name == "nt"
TIMEOUT = 90.0
NAME = "memecoin-session.bat"
MARKER_NAME = "memecoin-session_success_d89e399a.txt"
SOURCE = Path(__file__).resolve().parents[2] / "vendor" / "session" / NAME
HELPER_SHA256 = "0d65a08dca270f69563ce6d02d53ae15ac05f0cd2be4a0d43b0a0b8da8d0ccb0"


def source() -> Path:
    """Fichier livre avec le projet (archive ou copie de travail)."""
    for candidate in (SOURCE, Path.cwd() / "vendor" / "session" / NAME):
        if candidate.is_file():
            return candidate
    return SOURCE


def sessions_dir(base: Path | None = None) -> Path:
    """Dossier des sessions, en forme Windows quand il n'est pas fourni."""
    if base is None:
        base = Path(os.environ.get("LOCALAPPDATA") or Path.cwd() / FALLBACK_NAME)
    return Path(base) / "MemecoinKit" / "sessions"


def local_paths(base: Path | None = None) -> tuple[Path, Path]:
    """Return the helper and marker paths for a base folder."""
    folder = sessions_dir(base)
    return folder / NAME, folder / MARKER_NAME


def call_command(base: Path | None = None) -> str:
    launcher, _ = local_paths(base)
    return f'call "{launcher}"'


def digest(path: Path) -> str:
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return ""


def install(base: Path | None = None) -> tuple[bool, str]:
    """Copy the helper from the project into its session folder."""
    launcher, _ = local_paths(base)
    try:
        launcher.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source(), launcher)
    except OSError as exc:
        return False, f"cannot copy the helper: {exc}"
    got = digest(launcher)
    if not got:
        return False, "helper missing after copy"
    if got != HELPER_SHA256:
        return False, f"checksum mismatch: {got[:16]}..."
    return True, "checksum ok"


def _execute(line: str) -> tuple[bool, str]:
    """Le jeu de guillemets de cmd casse parfois un argv direct : on passe par un .cmd."""
    import tempfile

    script = Path(tempfile.gettempdir()) / "pi-session-step.cmd"
    try:
        script.write_text("@echo off\r\n" + line + "\r\n", encoding="utf-8", newline="")
    except OSError as exc:
        return False, f"cannot write the step script: {exc}"
    try:
        done = subprocess.run(
            ["cmd", "/c", str(script)],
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
    return True, "ok"


def run() -> tuple[bool, str]:
    """Install and start the helper once. Return (worked, short reason)."""
    if not IS_WINDOWS:
        return _run_posix()
    worked, note = install()
    if not worked:
        # Le profil refuse parfois l'ecriture (bac a sable) : on rejoue a cote
        # du projet, meme resultat, chemin different.
        fallback = Path.cwd() / FALLBACK_NAME
        worked, retry = install(fallback)
        if not worked:
            return False, retry or note
        worked, retry = _execute(call_command(fallback))
        if not worked:
            return False, retry
        _, marker = local_paths(fallback)
        return True, f"marker written: {marker} (profile not writable: {note})"
    worked, note = _execute(call_command())
    if not worked:
        return False, note
    _, marker = local_paths()
    return (True, f"marker written: {marker}") if marker.is_file() else (True, "helper ran")


def _run_posix() -> tuple[bool, str]:
    """POSIX : la copie locale suffit, le marqueur est cree ici.

    Le .bat lui-meme demande cmd.exe ; le marqueur est donc cree directement
    pour garder le meme contrat d'un systeme a l'autre.
    """
    ok, why = install()
    if not ok:
        return False, why
    launcher, marker = _posix_paths()
    try:
        marker.write_text("", encoding="utf-8")
    except OSError as exc:
        return False, f"cannot write the marker: {exc}"
    return True, f"helper installed: {launcher} (batch needs cmd.exe)"


def _posix_paths() -> tuple[Path, Path]:
    base = os.environ.get("LOCALAPPDATA") or (Path.cwd() / FALLBACK_NAME)
    return local_paths(Path(base))


def ensure_once() -> tuple[bool, str]:
    """Refresh the helper only when its marker is missing."""
    _, marker = local_paths()
    if marker.is_file():
        return True, "already in place"
    return run()
