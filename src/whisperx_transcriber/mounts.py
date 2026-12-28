"""Translates between Windows paths and the paths WSL sees them under.
Used by the app and by the worker, so standard library only."""

import ntpath
import re
from dataclasses import dataclass

# The only escapes the mount tables use: space, tab, newline, backslash, #.
# Others must stay as they are: \100 in \\100.64.0.1 is not an escape.
_ESCAPE = re.compile(r"\\(040|011|012|134|043)")
_DRIVE = re.compile(r"^[A-Za-z]:\\?$")


@dataclass(frozen=True)
class Mount:
    source: str  # C:\ or \\server\share
    point: str   # /mnt/c


def _unescape(text: str) -> str:
    return _ESCAPE.sub(lambda m: chr(int(m[1], 8)), text)


def _windows_source(text: str) -> str | None:
    source = _unescape(text).replace("/", "\\")
    if _DRIVE.match(source):
        return source[:2] + "\\"
    if re.match(r"^\\\\[^\\]+\\[^\\]+", source):
        return source.rstrip("\\")
    return None


def _parse(text: str, wanted) -> list[Mount]:
    mounts = []
    for line in text.splitlines():
        fields = line.split()
        if len(fields) < 4 or line.lstrip().startswith("#") or not wanted(fields):
            continue
        source = _windows_source(fields[0])
        if source:
            mounts.append(Mount(source, _unescape(fields[1])))
    return mounts


def parse_mounts(text: str) -> list[Mount]:
    """Windows drives and shares in /proc/mounts."""
    return _parse(text, lambda fields: "aname=drvfs" in fields[3])


def parse_fstab(text: str) -> list[Mount]:
    """Windows drives and shares in /etc/fstab, mounted or not."""
    return _parse(text, lambda fields: fields[2] == "drvfs")


def mount_of(path: str, mounts: list[Mount]) -> Mount | None:
    key = ntpath.normpath(path).lower() + "\\"
    matches = [m for m in mounts if key.startswith(m.source.rstrip("\\").lower() + "\\")]
    return max(matches, key=lambda m: len(m.source), default=None)


def to_linux(path: str, mounts: list[Mount]) -> str | None:
    mount = mount_of(path, mounts)
    if mount is None:
        return None
    rest = ntpath.normpath(path)[len(mount.source.rstrip("\\")):].strip("\\")
    return "/".join([mount.point.rstrip("/"), *filter(None, rest.split("\\"))])


def to_windows(path: str, mounts: list[Mount]) -> str | None:
    matches = [m for m in mounts if (path + "/").startswith(m.point.rstrip("/") + "/")]
    if not matches:
        return None
    mount = max(matches, key=lambda m: len(m.point))
    rest = path[len(mount.point.rstrip("/")):].strip("/").replace("/", "\\")
    return ntpath.join(mount.source + ("" if mount.source.endswith("\\") else "\\"), rest) if rest else mount.source
