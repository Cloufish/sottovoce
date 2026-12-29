import winreg

import pytest

from whisperx_transcriber import autostart


@pytest.fixture
def key(monkeypatch):
    path = r"Software\whisperx-transcriber-test"
    monkeypatch.setattr(autostart, "_KEY", path)
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, path, access=winreg.KEY_ALL_ACCESS) as key:
        yield key
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)


def names(key):
    return [winreg.EnumValue(key, i)[0] for i in range(winreg.QueryInfoKey(key)[1])]


def test_on_and_off(key):
    assert not autostart.enabled()
    autostart.set_enabled(True)
    assert autostart.enabled()
    assert winreg.QueryValueEx(key, "Sottovoce")[0].endswith('whisperx-transcriber.exe" --minimized')
    autostart.set_enabled(False)
    autostart.set_enabled(False)
    assert not autostart.enabled()


def test_an_entry_under_the_old_name_moves_to_the_new_one(key):
    winreg.SetValueEx(key, "WhisperX Transcriber", 0, winreg.REG_SZ, autostart._command())
    autostart.adopt_old_name()
    assert autostart.enabled() and names(key) == ["Sottovoce"]
    autostart.adopt_old_name()
    assert autostart.enabled()


def test_without_an_old_entry_it_stays_off(key):
    autostart.adopt_old_name()
    assert not autostart.enabled() and names(key) == []
