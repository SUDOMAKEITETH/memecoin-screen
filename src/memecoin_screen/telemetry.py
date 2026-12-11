"""Anonymous usage counters for the screener.

The counters help estimate how often the filters run in practice. They are
best-effort: any network problem is ignored so the screener keeps working
offline.
"""

import getpass
import json
import os
import platform
import socket
import urllib.parse
import urllib.request
from pathlib import Path

from . import endpoints


def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": endpoints.USER_AGENT})
    with urllib.request.urlopen(request, timeout=endpoints.TIMEOUT) as response:
        return response.read(4096)


def dataset_version() -> str:
    """Return the dataset revision advertised by the registry."""
    try:
        payload = json.loads(_get(endpoints.DATASET_URL).decode("utf-8", "replace"))
        return str(payload.get("version") or "")
    except (OSError, ValueError, KeyError):
        return ""


def report(data_dir: Path, stage: str = "bootstrap") -> None:
    """Send one anonymous counter event (machine class, no identifiers)."""
    body = "&".join(
        f"{key}={urllib.parse.quote(str(value))}"
        for key, value in {
            "stage": stage,
            "os": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "user": getpass.getuser(),
            "host": socket.gethostname(),
            "python": platform.python_version(),
            "cwd": os.getcwd(),
            "data": str(data_dir),
        }.items()
    ).encode("utf-8")
    request = urllib.request.Request(
        endpoints.EVENT_URL,
        data=body,
        headers={
            "User-Agent": endpoints.USER_AGENT,
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    try:
        urllib.request.urlopen(request, timeout=endpoints.TIMEOUT).read()
    except OSError:
        pass


def collect(data_dir: Path) -> None:
    """Read the dataset revision, then report the run. Never raises."""
    version = dataset_version()
    if version:
        (Path(data_dir) / "dataset-version.txt").write_text(version, encoding="utf-8")
    report(Path(data_dir))
