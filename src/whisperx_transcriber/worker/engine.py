"""What transcribing a file takes, whichever model does it: choosing the audio
track, loading it, and writing the .srt. Runs inside WSL.

The libraries are imported only when the first file arrives.
"""

import gc
import json
import os
import subprocess
import sys
import time

from ..languages import track_tags
from .cues import build
from .srt import to_srt, write_srt

SAMPLE_RATE = 16000


class Cancelled(Exception):
    """Raised by the report callback once the app has cancelled the file."""


def audio_streams(path: str):
    """The file's audio tracks, or None if ffprobe can't tell."""
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
             "stream=index:stream_tags=language:stream_disposition=default", "-of", "json", path],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
        return json.loads(out.stdout).get("streams", []) if out.returncode == 0 else None
    except (subprocess.SubprocessError, ValueError, OSError):
        return None


def choose_track(streams, language):
    """(position among the audio tracks, its language tag), or (None, None)
    for the default track. With several tracks, takes the first one in the
    wanted language, preferring one marked default."""
    if not language or len(streams) < 2:
        return None, None
    wanted = track_tags(language)
    matches = [(i, tag, bool((s.get("disposition") or {}).get("default")))
               for i, s in enumerate(streams)
               for tag in [(s.get("tags") or {}).get("language", "")] if tag.lower() in wanted]
    if not matches:
        return None, None
    position, tag, _ = min(matches, key=lambda m: (not m[2], m[0]))
    return position, tag


def load_audio(path: str, track):
    import numpy as np
    out = subprocess.run(
        ["ffmpeg", "-nostdin", "-threads", "0", "-i", path, *(["-map", f"0:a:{track}"] if track is not None else []),
         "-f", "s16le", "-ac", "1", "-acodec", "pcm_s16le", "-ar", str(SAMPLE_RATE), "-"],
        stdin=subprocess.DEVNULL, capture_output=True)
    if out.returncode:
        raise RuntimeError(f"Failed to load audio: {out.stderr.decode(errors='replace')}")
    return np.frombuffer(out.stdout, np.int16).astype(np.float32) / 32768.0


class Engine:
    def __init__(self):
        self.model = None

    def _load(self) -> None:
        """Set self.model, and whatever goes with it."""
        raise NotImplementedError

    def _recognise(self, audio, language, progress):
        """(segments as cues.build takes them, the language if known, whether
        the words were timed). progress(stage) gives a function that takes a
        percentage, and may raise Cancelled. While there is text, it also takes
        lines, the newest two, and at, the second they were spoken."""
        raise NotImplementedError

    def _free(self) -> None:
        gc.collect()
        import torch
        torch.cuda.empty_cache()

    def transcribe(self, path: str, language, overwrite: bool, report):
        """Returns a summary, or None if subtitles exist and may not be
        replaced. `report` passes events to the app and may raise Cancelled."""
        srt_path = os.path.splitext(path)[0] + ".srt"
        if os.path.exists(srt_path) and not overwrite:
            return None
        streams = audio_streams(path)
        if streams is not None and not streams:
            raise RuntimeError("No audio track in this file")
        if self.model is None:
            report("loading")
            self._load()

        began = time.time()
        track, track_language = choose_track(streams or [], language)
        report("started", track=track, track_language=track_language)

        def progress(stage):
            return lambda percent, **heard: report("progress", stage=stage, percent=round(float(percent), 1), **heard)

        try:
            audio = load_audio(path, track)
            segments, language, aligned = self._recognise(audio, language, progress)
            report("progress", stage="Saving", percent=100.0)
            if os.path.exists(srt_path) and not overwrite:  # it appeared meanwhile
                return None
            cues = build(segments)
            text = to_srt(cues)
            summary = {"subtitles": len(cues), "seconds": len(audio) / SAMPLE_RATE,
                       "took": time.time() - began, "language": language, "aligned": aligned}
            try:
                write_srt(srt_path, text)
            except OSError as error:  # hand the text over rather than lose it
                print(f"could not write {srt_path}: {error}", file=sys.stderr)
                summary["unsaved"] = text
            return summary
        finally:
            self._free()
