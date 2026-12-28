"""Finds media files that have no subtitles yet."""

import ntpath
import os
import time
from dataclasses import dataclass

from .profiles import Profile, path_key

MEDIA_EXTENSIONS = {".mp3", ".m4a", ".m4b", ".flac", ".wav", ".ogg", ".opus", ".aac",
                    ".mp4", ".mkv", ".webm", ".avi", ".mov", ".m4v"}
SKIP_FOLDERS = {"metadata", "extras", "trailers", "featurettes"}
SKIP_PREFIXES = (".", "~syncthing~")
# A file changed this recently may still be copying or syncing in.
MIN_AGE_SECONDS = 15 * 60


@dataclass
class Found:
    path: str
    profile: str
    language: str | None
    mtime: float


@dataclass
class ScanResult:
    files: list[Found]
    unavailable: list[str]


def extended(path: str) -> str:
    r"""The \\?\ form, which Windows accepts beyond 260 characters."""
    path = ntpath.normpath(path)
    if path.startswith("\\\\?\\"):
        return path
    if path.startswith("\\\\"):
        return "\\\\?\\UNC\\" + path[2:]
    return "\\\\?\\" + path


def is_media(path: str) -> bool:
    return ntpath.splitext(path)[1].lower() in MEDIA_EXTENSIONS


def _matching_subtitles(base: str, names) -> list[str]:
    """<base>.srt and <base>.<anything>.srt, e.g. movie.fr.srt."""
    prefix = base.lower() + "."
    return sorted(n for n in names if n.lower().startswith(prefix) and n.lower().endswith(".srt"))


def subtitles_beside(path: str) -> list[str]:
    folder, name = ntpath.split(path)
    try:
        return _matching_subtitles(ntpath.splitext(name)[0], os.listdir(extended(folder)))
    except OSError:
        return []


def media_in(folder: str, min_age: float = 0, now: float | None = None, stop_at=frozenset()):
    """Yields (path, mtime) of media without subtitles in a folder and below.
    Folders whose path_key is in stop_at are left out."""
    now = time.time() if now is None else now
    root = extended(folder)
    for current, folders, names in os.walk(root):
        shown = ntpath.normpath(folder + "\\" + current[len(root):])
        folders[:] = sorted(f for f in folders if f.lower() not in SKIP_FOLDERS and not f.startswith(".")
                            and path_key(ntpath.join(shown, f)) not in stop_at)
        subtitles = [n for n in names if n.lower().endswith(".srt")]
        for name in sorted(names):
            if not is_media(name) or name.startswith(SKIP_PREFIXES):
                continue
            if _matching_subtitles(ntpath.splitext(name)[0], subtitles):
                continue
            try:
                mtime = os.path.getmtime(ntpath.join(current, name))
            except OSError:  # it vanished, or the share dropped
                continue
            if now - mtime >= min_age:
                yield ntpath.join(shown, name), mtime


def scan(profiles: list[Profile], now: float | None = None, min_age: float = MIN_AGE_SECONDS) -> ScanResult:
    """Every folder of every profile, in order. A folder nested in another
    one is scanned on its own, with its own profile."""
    result = ScanResult([], [])
    roots = {path_key(folder) for profile in profiles for folder in profile.folders}
    for profile in profiles:
        for folder in profile.folders:
            if not os.path.isdir(extended(folder)):
                result.unavailable.append(folder)
                continue
            result.files += [Found(path, profile.name, profile.language, mtime)
                             for path, mtime in media_in(folder, min_age, now, roots - {path_key(folder)})]
    return result
