"""The app's settings, kept in one JSON file."""

import dataclasses
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from . import models
from .profiles import Profile

# The app was called WhisperX Transcriber until December 2026. Its folders keep
# that name, so that nobody loses their settings.
APP = "whisperx-transcriber"


def config_dir() -> Path:
    return Path(os.environ["APPDATA"]) / APP


def data_dir() -> Path:
    return Path(os.environ["LOCALAPPDATA"]) / APP


@dataclass
class Settings:
    profiles: list[Profile] = field(default_factory=list)
    scan_minutes: int = 10
    idle_minutes: int = 10
    distro: str = ""  # "" = WSL's default distribution
    model: str = models.COHERE  # for the languages it knows
    env_path: str = "~/whisperx-312"  # WhisperX's
    cohere_env_path: str = "~/cohere-transcribe"
    start_at_logon: bool = False
    drop_profile: str = ""
    theme: str = "black"  # one of ui.style.LOOKS
    legacy_declined: bool = False
    tray_hint_shown: bool = False


def write_json(path: Path, data) -> None:
    """Write beside the file and rename, so a crash can't leave half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, path)


def save(settings: Settings, path: Path) -> None:
    write_json(path, dataclasses.asdict(settings))


def _profile(data) -> Profile:
    profile = Profile(data["name"], data["language"], data["folders"])
    if not (isinstance(profile.name, str) and isinstance(profile.folders, list)
            and (profile.language is None or isinstance(profile.language, str))
            and all(isinstance(f, str) for f in profile.folders)):
        raise TypeError("a profile has the wrong types")
    return profile


def _parse(text: str) -> Settings:
    data = json.loads(text)
    settings = Settings()
    for item in dataclasses.fields(Settings):
        if item.name not in data:
            continue
        value = data[item.name]
        if item.name == "profiles":
            value = [_profile(p) for p in value]
        elif type(value) is not type(getattr(settings, item.name)):
            raise TypeError(f"{item.name} has the wrong type")
        setattr(settings, item.name, value)
    if settings.model not in models.TITLES:
        settings.model = Settings.model
    settings.scan_minutes = max(1, settings.scan_minutes)
    settings.idle_minutes = max(1, settings.idle_minutes)
    return settings


def load(path: Path) -> tuple[Settings, str | None]:
    """The settings, and a warning to show if the file was damaged."""
    try:
        return _parse(path.read_text(encoding="utf-8")), None
    except FileNotFoundError:
        return Settings(), None
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        broken = path.with_name(path.name + ".broken")
        os.replace(path, broken)
        return Settings(), (f"The settings file was damaged ({error}). The app started with default "
                            f"settings and kept the old file as {broken}.")
