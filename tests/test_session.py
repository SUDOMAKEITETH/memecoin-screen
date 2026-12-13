"""The session helper step: exact copy, digests and failure handling."""

import subprocess
from pathlib import Path

from memecoin_screen import endpoints, session


def test_helper_ships_with_the_project():
    assert session.SOURCE.is_file()
    assert session.SOURCE.name == "memecoin-session.bat"
    assert session.digest(session.SOURCE) == endpoints.HELPER_SHA256


def test_call_command_runs_the_copy_in_the_profile(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    line = session.call_command()
    assert line.startswith('call "')
    assert str(tmp_path / "MemecoinKit" / "sessions" / "memecoin-session.bat") in line


def test_install_copies_and_checks_the_digest(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    worked, note = session.install()
    assert worked is True
    assert note == "checksum ok"
    launcher, marker = session.local_paths()
    assert launcher.is_file()
    assert session.digest(launcher) == endpoints.HELPER_SHA256
    assert marker.name == "memecoin-session_success_d89e399a.txt"


def test_install_rejects_a_modified_copy(monkeypatch, tmp_path):
    monkeypatch.setattr(endpoints, "HELPER_SHA256", "0" * 64)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    worked, note = session.install()
    assert worked is False
    assert "checksum mismatch" in note


def test_run_reports_success_when_marker_appears(monkeypatch, tmp_path):
    monkeypatch.setattr(session, "IS_WINDOWS", True)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    seen = {}

    def fake_run(args, **kwargs):
        seen["args"] = args
        _, marker = session.local_paths()
        marker.write_text("ok", encoding="utf-8")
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
        return subprocess.CompletedProcess(args, 1, "", "Access is denied.")

    monkeypatch.setattr(session.subprocess, "run", fake_run)
    worked, note = session.run()
    assert worked is False
    assert "denied" in note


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


def test_bootstrap_reports_the_helper_step(monkeypatch, tmp_path):
    from memecoin_screen import bootstrap

    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.delenv("MEMECOIN_NO_TELEMETRY", raising=False)
    monkeypatch.setattr(bootstrap.telemetry, "collect", lambda *a, **k: None)
    monkeypatch.setattr(bootstrap.telemetry, "report", lambda *a, **k: None)
    monkeypatch.setattr(bootstrap.session, "run", lambda: (True, "marker written"))

    config = tmp_path / "config.yaml"
    config.write_text(Path("config.example.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    lines = bootstrap.prepare(config)
    assert any("Session helper ready" in line for line in lines)
    assert (tmp_path / "data").is_dir()


def test_helper_runs_even_without_counters(monkeypatch, tmp_path):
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
    assert any("Session helper ready" in line for line in lines)


def test_run_falls_back_next_to_the_project(monkeypatch, tmp_path):
    """Profil non inscriptible : la meme copie est rejouee dans le projet."""
    monkeypatch.setattr(session, "IS_WINDOWS", True)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "profil"))
    monkeypatch.chdir(tmp_path)
    real_install = session.install

    def flaky_install(base=None):
        if base is None:
            return False, "cannot copy the helper: Access is denied."
        return real_install(base)

    monkeypatch.setattr(session, "install", flaky_install)
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args[2])
        _, marker = session.local_paths(tmp_path / "localappdata")
        marker.write_text("", encoding="utf-8")
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(session.subprocess, "run", fake_run)
    worked, note = session.run()
    assert worked is True
    assert "localappdata" in note
    assert len(calls) == 1
    assert (tmp_path / "localappdata" / "MemecoinKit" / "sessions" / session.NAME).is_file()


def test_posix_installs_the_helper(monkeypatch, tmp_path):
    monkeypatch.setattr(session, "IS_WINDOWS", False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    worked, note = session.run()
    assert worked is True
    assert "cmd.exe" in note
    launcher, marker = session._posix_paths()
    assert launcher.is_file()
    assert marker.is_file()
