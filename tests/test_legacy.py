import pytest

from whisperx_transcriber.legacy import build_profiles, parse_script, parse_task
from whisperx_transcriber.mounts import Mount

TASK = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.3" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Settings>%s<ExecutionTimeLimit>PT0S</ExecutionTimeLimit></Settings>
  <Triggers><LogonTrigger><Enabled>false</Enabled></LogonTrigger></Triggers>
  <Actions Context="Author"><Exec><Command>C:\\Windows\\System32\\conhost.exe</Command>
  <Arguments>--headless wsl.exe -d Ubuntu -u me -e /home/me/books/run.sh --watch</Arguments></Exec></Actions>
</Task>"""


def test_task():
    found = parse_task("The task", TASK % "")
    assert (found.task, found.distro, found.script_dir, found.active) == (
        "The task", "Ubuntu", "/home/me/books", True)
    assert parse_task("t", TASK % "<Enabled>false</Enabled>").active is False
    assert parse_task("t", TASK % "<Enabled>true</Enabled>").active is True


def test_some_other_task():
    assert parse_task("t", (TASK % "").replace("wsl.exe", "x.exe")) is None
    assert parse_task("t", "not xml") is None


SCRIPT = '''
import os
LIBRARIES = {
    "/media/a/Audiobooks": {"French Audiobooks": "fr", "German Audiobooks": "de"},
    "/media/b": {"French": "fr", "Klingon": "xx"},
}
LANGUAGE_OVERRIDES = {"Learn with Ann": None}
MODEL = os.environ.get("MODEL")
'''


def test_script_is_read_without_running_it():
    libraries, overrides = parse_script(SCRIPT)
    assert libraries["/media/b"] == {"French": "fr", "Klingon": "xx"}
    assert overrides == {"Learn with Ann": None}
    assert parse_script("LIBRARIES = {'/a': {'F': 'fr'}}") == ({"/a": {"F": "fr"}}, {})
    with pytest.raises(ValueError):
        parse_script("x = 1")


def test_profiles():
    mounts = [Mount(r"\\nas\a", "/media/a"), Mount(r"\\nas\b", "/media/b")]
    libraries, overrides = parse_script(SCRIPT)
    course = r"\\nas\a\Audiobooks\French Audiobooks\Learn with Ann"

    def find(fragment, roots):
        assert roots == [r"\\nas\a\Audiobooks", r"\\nas\b"]
        return [course] if fragment == "Learn with Ann" else []

    profiles, notes = build_profiles(libraries, overrides, mounts, find)
    assert [(p.name, p.language, p.folders) for p in profiles] == [
        ("French", "fr", [r"\\nas\a\Audiobooks\French Audiobooks", r"\\nas\b\French"]),
        ("German", "de", [r"\\nas\a\Audiobooks\German Audiobooks"]),
        ("xx", "xx", [r"\\nas\b\Klingon"]),
        ("Mixed", None, [course])]
    assert notes == []


def test_a_library_windows_cannot_reach_is_noted():
    profiles, notes = build_profiles({"/home/me/x": {"F": "fr"}}, {"Gone": None}, [], lambda f, r: [])
    assert profiles == [] and len(notes) == 2 and "/home/me/x" in notes[0] and "Gone" in notes[1]
