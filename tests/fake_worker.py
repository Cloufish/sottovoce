"""A worker with the real message loop and a pretend WhisperX. File names
decide what happens."""

import json
import os
import sys
import time

from whisperx_transcriber.worker.main import Unreachable, serve
from whisperx_transcriber.worker.srt import write_srt

state, model = sys.argv[1:3]
with open(os.path.join(state, "started"), "a") as f:
    f.write(model + "\n")


def first_time(name):
    marker = os.path.join(state, name)
    if os.path.exists(marker):
        return False
    open(marker, "w").close()
    return True


class Engine:
    def transcribe(self, path, language, overwrite, report):
        name = os.path.basename(path)
        srt = os.path.splitext(path)[0] + ".srt"
        if os.path.exists(srt) and not overwrite:
            return None
        if not os.path.exists(path):
            raise RuntimeError("Failed to load audio")
        report("loading")
        report("started", track=None, track_language=None)
        if "crash-always" in name or ("crash-once" in name and first_time("crashed")):
            print("CUDA driver went away", file=sys.stderr, flush=True)
            os._exit(3)
        if "fail" in name:
            raise RuntimeError("Invalid data found")
        while "slow" in name:
            report("progress", stage="Transcribing", percent=10.0)
            time.sleep(0.02)
        report("progress", stage="Transcribing", percent=50.0, lines=["Es war einmal", name], at=65.0)
        write_srt(srt, f"{language}\n")
        return {"subtitles": 3, "seconds": 60.0, "took": 1.0, "language": language or "de", "aligned": True}


def resolve(path):
    if "far" in path and "copies" not in path:
        raise Unreachable(None)
    if "mountable" in path and first_time("mounted"):
        raise Unreachable("/media/x")
    if "stale" in path and "copies" not in path:
        return path + ".not-here"
    return path


if "never-ready" in os.listdir(state):
    print("cannot import whisperx", file=sys.stderr, flush=True)
    sys.exit(1)
messages = open(os.dup(1), "w", encoding="utf-8", newline="\n")
serve(open(0, encoding="utf-8", closefd=False),
      lambda m: (messages.write(json.dumps(m) + "\n"), messages.flush()),
      Engine(), resolve, on_end=lambda: os._exit(0))
