"""Starts the app at logon, through the user's Run key."""

import sys
import winreg
from pathlib import Path

NAME = "WhisperX Transcriber"
_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _command() -> str:
    return f'"{Path(sys.executable).with_name("whisperx-transcriber.exe")}" --minimized'


def enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _KEY) as key:
            return winreg.QueryValueEx(key, NAME)[0] == _command()
    except OSError:
        return False


def set_enabled(on: bool) -> None:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _KEY, access=winreg.KEY_SET_VALUE) as key:
        if on:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, _command())
        else:
            try:
                winreg.DeleteValue(key, NAME)
            except FileNotFoundError:
                pass
