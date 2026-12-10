"""Shared fixture helpers. Socket and DNS access are forbidden in every test."""

import json
import socket
from collections.abc import Callable
from pathlib import Path
from typing import Any, NoReturn

import pytest
import yaml

from memecoin_screen.config import Config, load_config

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail a test if it accidentally attempts to use the network."""

    def blocked(*args: object, **kwargs: object) -> NoReturn:
        raise AssertionError("Tests must not access the network")

    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)


@pytest.fixture
def fixture_json() -> Callable[[str], Any]:
    """Return a reader for fixture files."""

    def read(name: str) -> Any:
        return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))

    return read


@pytest.fixture
def config_path(tmp_path: Path, fixture_json: Callable[[str], Any]) -> Path:
    """Write the test policy to a temporary YAML file."""
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(fixture_json("policy")), encoding="utf-8")
    return path


@pytest.fixture
def policy(config_path: Path) -> Config:
    """Return a validated test policy."""
    return load_config(config_path)
