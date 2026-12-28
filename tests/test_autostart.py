import winreg

from whisperx_transcriber import autostart


def test_round_trip_in_a_scratch_key(monkeypatch):
    key = r"Software\whisperx-transcriber-test"
    monkeypatch.setattr(autostart, "_KEY", key)
    winreg.CreateKey(winreg.HKEY_CURRENT_USER, key).Close()
    try:
        assert not autostart.enabled()
        autostart.set_enabled(True)
        assert autostart.enabled()
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            value = winreg.QueryValueEx(k, autostart.NAME)[0]
        assert value.endswith('whisperx-transcriber.exe" --minimized')
        autostart.set_enabled(False)
        autostart.set_enabled(False)
        assert not autostart.enabled()
    finally:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
