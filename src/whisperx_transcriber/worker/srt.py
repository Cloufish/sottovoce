"""Writes subtitles in the .srt format."""

import os


def timestamp(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    return f"{ms // 3600000:02}:{ms % 3600000 // 60000:02}:{ms % 60000 // 1000:02},{ms % 1000:03}"


def to_srt(segments) -> str:
    blocks = []
    for segment in segments:
        text = segment.get("text", "").strip()
        if not text or segment.get("start") is None or segment.get("end") is None:
            continue
        blocks.append(f"{len(blocks) + 1}\n{timestamp(segment['start'])} --> "
                      f"{timestamp(segment['end'])}\n{text}\n")
    return "\n".join(blocks)


def write_srt(path: str, text: str) -> None:
    """Write beside the media and rename, so a half-written file never looks
    finished to this app, a media server or a sync tool."""
    part = path + ".part"
    try:
        with open(part, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(part, path)
    except BaseException:
        if os.path.exists(part):
            os.remove(part)
        raise
