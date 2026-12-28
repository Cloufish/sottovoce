"""A profile is a language and the folders it applies to."""

import ntpath
from dataclasses import dataclass, field


@dataclass
class Profile:
    name: str
    language: str | None = None  # None = auto-detect
    folders: list[str] = field(default_factory=list)


def path_key(path: str) -> str:
    """A form of a Windows path that is equal for equal files."""
    return ntpath.normpath(path).lower()


def _contains(folder_key: str, key: str) -> bool:
    return key == folder_key or key.startswith(folder_key.rstrip("\\") + "\\")


def profile_for(path: str, profiles: list[Profile]) -> Profile | None:
    """The profile whose folder is the closest one above this path."""
    key = path_key(path)
    best, best_length = None, -1
    for profile in profiles:
        for folder in profile.folders:
            folder_key = path_key(folder)
            if len(folder_key) > best_length and _contains(folder_key, key):
                best, best_length = profile, len(folder_key)
    return best


def owner_of_folder(folder: str, profiles: list[Profile]) -> Profile | None:
    key = path_key(folder)
    return next((p for p in profiles if any(path_key(f) == key for f in p.folders)), None)
