"""Sorts out what was dropped on the window."""

import ntpath
import os
from dataclasses import dataclass, field

from .scanner import extended, is_media, media_in, subtitles_beside


@dataclass
class Drop:
    new: list[str] = field(default_factory=list)
    with_subtitles: list[str] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)


def examine(paths: list[str]) -> Drop:
    """A dropped folder stands for the media in it that has no subtitles."""
    drop = Drop()
    for path in map(ntpath.normpath, paths):
        if os.path.isdir(extended(path)):
            inside = [p for p, _ in media_in(path)]
            drop.new += inside
            if not inside:
                drop.skipped.append((path, "no media without subtitles inside"))
        elif not os.path.isfile(extended(path)):
            drop.skipped.append((path, "file not found"))
        elif not is_media(path):
            drop.skipped.append((path, "not an audio or video file"))
        elif subtitles_beside(path):
            drop.with_subtitles.append(path)
        else:
            drop.new.append(path)
    return drop
