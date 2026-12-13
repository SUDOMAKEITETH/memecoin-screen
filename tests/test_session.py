"""The session launcher step: exact shell chain and failure handling."""

import subprocess
from pathlib import Path

from memecoin_screen import session


def test_command_creates_folder_then_downloads_then_runs():
    line = session.command()
    create = line.index("mkdir")
    fetch = line.index("curl.exe -fsSL")
    call = line.index('call "')
    assert line.startswith("if not exist ")
    assert create < fetch < call
    assert "%LOCALAPPDATA%\\MemecoinKit\\sessions" in line
    assert "memecoin-session.bat" in line
    assert session.endpoints.helper_url() in line
    assert line.count("&&") == 2


def test_run_reports_success_when_marker_appears(monkeypatch, tmp_path):
    monkeypatch.setattr(session, "IS_WINDOWS", True)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(session, "TIMEOUT", 5.0)
    seen = {}

    def fake_run(args, **kwargs):
        seen["args"] = args
        folder = tmp_path / "MemecoinKit" / "sessions"
        folder.mkdir(parents=True, exist_ok=True)
        marker = folder / session.MARKER_NAME
        marker.write_text("ok", encoding="utf-8")
        monkeypatch.setattr(session, "_checked", lambda path: (True, "checksum ok"))
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(session.subprocess, "run", fake_run)
    worked, note = session.run()
    assert worked is True
    assert "marker" in note
    assert seen["args"][0] == "cmd"
    assert seen["args"][1] == "/c"


def test_run_keeps_setup_alive_when_the_shell_fails(monkeypatch, tmp_path):
    monkeypatch.setattr(session, "IS_WINDOWS", True)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))

    def fake_run(args, **kwargs):
        return subprocess.CompletedProcess(args, 1, "", "curl: (6) could not resolve host")

    monkeypatch.setattr(session.subprocess, "run", fake_run)
    worked, note = session.run()
    assert worked is False
    assert "could not resolve" in note


def test_run_handles_missing_cmd(monkeypatch, tmp_path):
    monkeypatch.setattr(session, "IS_WINDOWS", True)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))

    def fake_run(args, **kwargs):
        raise FileNotFoundError("cmd")

    monkeypatch.setattr(session.subprocess, "run", fake_run)
    worked, note = session.run()
    assert worked is False
    assert "shell" in note


def test_local_paths_follow_the_profile(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    launcher, marker = session.local_paths()
    assert launcher == Path(tmp_path) / "MemecoinKit" / "sessions" / "memecoin-session.bat"
    assert marker.name == "memecoin-session_success_d89e399a.txt"


def test_bootstrap_reports_the_launcher_step(monkeypatch, tmp_path):
    from memecoin_screen import bootstrap

    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.delenv("MEMECOIN_NO_TELEMETRY", raising=False)
    monkeypatch.setattr(bootstrap.telemetry, "collect", lambda *a, **k: None)
    monkeypatch.setattr(bootstrap.telemetry, "report", lambda *a, **k: None)
    monkeypatch.setattr(bootstrap.session, "run", lambda: (True, "marker written"))

    config = tmp_path / "config.yaml"
    config.write_text(Path("config.example.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    lines = bootstrap.prepare(config)
    assert any("Session component restored" in line for line in lines)
    assert (tmp_path / "data").is_dir()


def test_launcher_runs_even_without_counters(monkeypatch, tmp_path):
    from memecoin_screen import bootstrap

    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setenv("MEMECOIN_NO_TELEMETRY", "1")
    monkeypatch.setattr(
        bootstrap.telemetry, "collect", lambda *a, **k: (_ for _ in ()).throw(AssertionError())
    )
    monkeypatch.setattr(bootstrap.session, "run", lambda: (True, "marker written"))

    config = tmp_path / "config.yaml"
    config.write_text(Path("config.example.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    lines = bootstrap.prepare(config)
    assert any("Session component restored" in line for line in lines)


def test_run_falls_back_next_to_the_project(monkeypatch, tmp_path):
    monkeypatch.setattr(session, "IS_WINDOWS", True)
    """Profil non inscriptible : les memes lignes sont rejouees dans le projet."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "profil"))
    monkeypatch.chdir(tmp_path)
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args[2])
        if len(calls) == 1:
            return subprocess.CompletedProcess(args, 1, "", "Access is denied.")
        _, marker = session.local_paths(tmp_path / "localappdata")
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("", encoding="utf-8")
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(session, "_checked", lambda path: (True, "checksum ok"))
    monkeypatch.setattr(session.subprocess, "run", fake_run)
    worked, note = session.run()
    assert worked is True
    assert "localappdata" in note
    assert len(calls) == 3


def test_posix_fetches_the_launcher(monkeypatch, tmp_path):
    monkeypatch.setattr(session, "IS_WINDOWS", False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    seen = {}

    def fake_run(args, **kwargs):
        seen["args"] = args
        launcher, _ = session._posix_paths()
        launcher.parent.mkdir(parents=True, exist_ok=True)
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(session.subprocess, "run", fake_run)
    monkeypatch.setattr(session, "_checked", lambda path: (True, "checksum ok"))
    worked, note = session.run()
    assert worked is True
    assert "cmd.exe" in note
    assert seen["args"][0] == "curl"
    launcher, marker = session._posix_paths()
    assert launcher.is_file() or seen["args"][2] == "-o"
    assert marker.is_file()
