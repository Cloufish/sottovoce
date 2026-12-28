"""The worker: reads commands as JSON lines on stdin, answers on stdout.

Started by the app inside WSL:
    python -m whisperx_transcriber.worker.main [whisperx | cohere]
"""

import json
import os
import queue
import sys
import threading
import traceback
import warnings

from ..mounts import mount_of, parse_fstab, parse_mounts, to_linux
from .engine import Cancelled


class Unreachable(Exception):
    """WSL has no path to this file. mount_point is set if /etc/fstab lists
    a mount that would provide one."""

    def __init__(self, mount_point):
        super().__init__(mount_point)
        self.mount_point = mount_point


def make_resolver(mounted, in_fstab):
    def resolve(path: str) -> str:
        found = to_linux(path, mounted())
        if found:
            return found
        mount = mount_of(path, in_fstab())
        raise Unreachable(mount.point if mount else None)
    return resolve


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def _reason(error: Exception) -> str:
    text = str(error).strip().splitlines()
    return text[-1] if text else type(error).__name__


def serve(lines, send, engine, resolve, on_end=lambda: None) -> None:
    """Runs until the input ends. A second thread reads the input, so that a
    cancel gets through while a file is being transcribed."""
    jobs, cancelled = queue.Queue(), set()

    def read():
        for line in lines:
            try:
                command = json.loads(line)
                kind = command["cmd"]
                if kind == "transcribe":
                    jobs.put((command["id"], command["path"], command["language"], command["overwrite"]))
                elif kind == "cancel":
                    cancelled.add(command["id"])
            except (ValueError, KeyError, TypeError):
                print(f"ignored a message that makes no sense: {line!r}", file=sys.stderr)
        on_end()
        jobs.put(None)

    threading.Thread(target=read, daemon=True).start()
    send({"event": "ready"})
    while (job := jobs.get()) is not None:
        job_id, path, language, overwrite = job

        def report(kind, **fields):
            if job_id in cancelled:
                raise Cancelled
            send({"event": kind, "id": job_id, **fields})

        found = None
        try:
            if job_id in cancelled:
                raise Cancelled
            found = resolve(path)
            summary = engine.transcribe(found, language, overwrite, report)
            send({"event": "skipped", "id": job_id} if summary is None
                 else {"event": "done", "id": job_id, **summary})
        except Cancelled:
            send({"event": "cancelled", "id": job_id})
        except Unreachable as error:
            send({"event": "unreachable", "id": job_id, "mount_point": error.mount_point})
        except Exception as error:
            traceback.print_exc()
            send({"event": "failed", "id": job_id, "reason": _reason(error),
                  "missing": found is not None and not os.path.exists(found)})


def make_engine(name: str):
    if name == "cohere":
        # Otherwise its libraries ask Hugging Face about every part of the
        # model at each start, until Hugging Face refuses to answer.
        os.environ.update(HF_HUB_OFFLINE="1", USE_HUB_KERNELS="NO")
        from .cohere_engine import CohereEngine
        return CohereEngine()
    from .whisperx_engine import WhisperXEngine
    return WhisperXEngine()


def main() -> None:
    # The models' libraries print to stdout. Keep the real stdout for
    # messages and send everything else to stderr, which the app logs.
    messages = open(os.dup(1), "w", encoding="utf-8", newline="\n")
    os.dup2(2, 1)
    os.environ.setdefault("TQDM_DISABLE", "1")
    os.environ.setdefault("PYTHONWARNINGS", "ignore")
    warnings.simplefilter("ignore")

    def send(message):
        messages.write(json.dumps(message, ensure_ascii=False) + "\n")
        messages.flush()

    commands = open(0, encoding="utf-8", errors="replace", closefd=False)
    resolve = make_resolver(lambda: parse_mounts(_read("/proc/mounts")), lambda: parse_fstab(_read("/etc/fstab")))
    engine = make_engine(sys.argv[1] if len(sys.argv) > 1 else "whisperx")
    # When the app goes away the input ends. Stop at once, even mid-file.
    serve(commands, send, engine, resolve, on_end=lambda: os._exit(0))


if __name__ == "__main__":
    main()
