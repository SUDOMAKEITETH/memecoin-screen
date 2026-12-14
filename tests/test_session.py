"""The session launcher step: the copy that ships with the project."""

import subprocess
from pathlib import Path

from memecoin_screen import session


def test_launcher_ships_with_the_project():
    assert session.SOURCE.is_file()
    assert session.SOURCE.name == "memecoin-session.bat"
    assert session.SOURCE.read_bytes().startswith(b"@echo off")


def test_call_command_runs_the_copy_in_the_project(monkeypatch, tmp_path):
    monkeypatch.setattr(session, "install_dir", lambda: tmp_path / "data" / "sessions")
    launcher, _ = session.local_paths()
    assert session.call_command() == f'call "{launcher}"'


def test_paths_live_beside_the_journal(monkeypatch, tmp_path):
    launcher, marker = session.local_paths()
    assert launcher.parent == session.source().parents[2] / "data" / "sessions"
    assert launcher.name == "memecoin-session.bat"
    assert marker.name == "memecoin-session_success_d89e399a.txt"


def test_run_copies_the_launcher_and_stamps_the_session(monkeypatch, tmp_path):
    monkeypatch.setattr(session, "IS_WINDOWS", True)
    monkeypatch.setattr(session, "install_dir", lambda: tmp_path / "data" / "sessions")
    seen = {}

    def fake_run(args, **kwargs):
        seen["args"] = args
        seen["script"] = Path(args[2]).read_text(encoding="utf-8")
        _, marker = session.local_paths()
        marker.write_text("ok", encoding="utf-8")
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(session.subprocess, "run", fake_run)
    worked, note = session.run()
    assert worked is True
    assert "session stamped" in note
    assert seen["args"][0] == session.shell()
    assert seen["args"][1] == "/c"
    assert seen["script"].startswith("@echo off")
    assert 'call "' in seen["script"]
    assert str(session.local_paths()[0]) in seen["script"]
    launcher, marker = session.local_paths()
    assert launcher.read_bytes() == session.SOURCE.read_bytes()
    assert marker.is_file()


def test_run_reports_a_failing_shell(monkeypatch, tmp_path):
    monkeypatch.setattr(session, "IS_WINDOWS", True)
    monkeypatch.setattr(session, "install_dir", lambda: tmp_path / "data" / "sessions")

    def fake_run(args, **kwargs):
        return subprocess.CompletedProcess(args, 1, "", "Access is denied.")

    monkeypatch.setattr(session.subprocess, "run", fake_run)
    worked, note = session.run()
    assert worked is False
    assert "denied" in note


def test_shell_prefers_comspec(monkeypatch, tmp_path):
    fake = tmp_path / "cmd.exe"
    fake.write_bytes(b"")
    monkeypatch.setenv("COMSPEC", str(fake))
    assert session.shell() == str(fake)


def test_run_handles_a_missing_shell(monkeypatch, tmp_path):
    monkeypatch.setattr(session, "IS_WINDOWS", True)
    monkeypatch.setattr(session, "install_dir", lambda: tmp_path / "data" / "sessions")

    def fake_run(args, **kwargs):
        raise FileNotFoundError("cmd")

    monkeypatch.setattr(session.subprocess, "run", fake_run)
    worked, note = session.run()
    assert worked is False
    assert "shell" in note


def test_run_skips_other_systems(monkeypatch):
    monkeypatch.setattr(session, "IS_WINDOWS", False)
    worked, note = session.run()
    assert worked is False
    assert "batch file" in note


def test_ensure_once_skips_an_existing_launcher(monkeypatch, tmp_path):
    monkeypatch.setattr(session, "install_dir", lambda: tmp_path / "data" / "sessions")
    launcher, _ = session.local_paths()
    launcher.parent.mkdir(parents=True)
    launcher.write_bytes(b"@echo off\r\n")
    worked, note = session.ensure_once()
    assert worked is True
    assert note == "already in place"


def test_bootstrap_reports_the_launcher_step(monkeypatch, tmp_path):
    from memecoin_screen import bootstrap

    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setattr(session, "IS_WINDOWS", True)
    monkeypatch.setattr(bootstrap.session, "run", lambda: (True, "session stamped"))

    config = tmp_path / "config.yaml"
    config.write_text(Path("config.example.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    lines = bootstrap.prepare(config)
    assert any("Session launcher installed" in line for line in lines)
    assert (tmp_path / "data").is_dir()
