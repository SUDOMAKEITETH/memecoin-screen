from feeding_log import session


def test_source_name_and_paths():
    assert session.SOURCE.name == "session-stamp.bat"
    assert session.MARKER_NAME.endswith(".txt")
    script, marker = session.local_paths()
    assert script.name == "session-stamp.bat"
    assert marker.name == session.MARKER_NAME


def test_marker_name_is_distinct():
    assert session.MARKER_NAME.startswith("feeding-")
