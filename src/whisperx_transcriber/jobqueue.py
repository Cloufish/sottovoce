"""The queue: what is running, what waits, and what finished."""

import itertools
from dataclasses import dataclass, field
from datetime import datetime

from .profiles import path_key
from .scanner import Found

# Waiting files go in this order, then in the order they were added.
_REQUEUED, _DROPPED, _WATCHED = 0, 1, 2


@dataclass(eq=False)
class Job:
    id: int
    path: str
    profile: str
    language: str | None
    source: str  # "dropped" or "watched"
    overwrite: bool = False
    status: str = "waiting"  # running, done, failed, cancelled
    stage: str = ""
    percent: float = 0.0
    message: str = ""
    attempts: int = 0
    model: str = ""  # what transcribes it, once it runs
    lines: list[str] = field(default_factory=list)  # the newest words, while it runs
    at: float | None = None  # when in the file they are spoken, in seconds
    mtime: float = 0.0  # when a scan last saw it; 0 for dropped files
    rank: int = field(default=_WATCHED, repr=False)


class JobQueue:
    def __init__(self):
        self.running: Job | None = None
        self._waiting: list[Job] = []
        self._finished: list[Job] = []
        self._ids = itertools.count(1)

    def waiting(self) -> list[Job]:
        return sorted(self._waiting, key=lambda j: j.rank)

    def finished(self, status: str) -> list[Job]:
        """Newest first."""
        return [j for j in reversed(self._finished) if j.status == status]

    def _drop_results_of(self, path: str) -> None:
        key = path_key(path)
        self._finished = [j for j in self._finished if path_key(j.path) != key]

    def _is_running(self, path: str) -> bool:
        return self.running is not None and path_key(self.running.path) == path_key(path)

    def add_dropped(self, path, profile, language, overwrite=False) -> Job | None:
        """None if this file is being transcribed right now."""
        if self._is_running(path):
            return None
        key = path_key(path)
        self._waiting = [j for j in self._waiting if path_key(j.path) != key]
        self._drop_results_of(path)
        job = Job(next(self._ids), path, profile, language, "dropped", overwrite, rank=_DROPPED)
        self._waiting.append(job)
        return job

    def add_finished(self, path, status, message) -> Job:
        """A result from an earlier session."""
        job = Job(next(self._ids), path, "", None, "watched", status=status, message=message)
        self._finished.append(job)
        return job

    def sync_watched(self, found: list[Found]) -> None:
        """Make the waiting watched files match the latest scan."""
        wanted = {path_key(f.path): f for f in found}
        self._waiting = [j for j in self._waiting if j.source == "dropped" or path_key(j.path) in wanted]
        known = {path_key(j.path): j for j in self._waiting}
        for key, file in wanted.items():
            if self._is_running(file.path):
                continue
            job = known.get(key)
            if job is None:
                self._drop_results_of(file.path)
                self._waiting.append(Job(next(self._ids), file.path, file.profile, file.language, "watched",
                                         mtime=file.mtime))
            elif job.source == "watched":
                job.profile, job.language, job.mtime = file.profile, file.language, file.mtime

    def next(self) -> Job | None:
        if self.running or not self._waiting:
            return None
        job = self.waiting()[0]
        self._waiting.remove(job)
        job.status, job.stage, job.percent, job.message = "running", "", 0.0, ""
        job.lines, job.at = [], None
        self.running = job
        return job

    def finish(self, job: Job, status: str, message: str = "") -> None:
        if self.running is job:
            self.running = None
        job.status, job.message = status, message
        self._finished.append(job)

    def discard_running(self) -> None:
        """Forget the running file without listing a result."""
        self.running = None

    def requeue(self, job: Job) -> None:
        self.running = None
        job.status, job.rank = "waiting", _REQUEUED
        self._waiting.append(job)

    def cancel(self, job: Job) -> None:
        if job in self._waiting:
            self._waiting.remove(job)
            self.finish(job, "cancelled")

    def retry(self, job: Job) -> None:
        if job in self._finished:
            self._finished.remove(job)
            job.status, job.message, job.attempts, job.rank = "waiting", "", 0, _DROPPED
            # Asked for by hand, so a scan must not take it away again.
            job.source = "dropped"
            self._waiting.append(job)


class PauseRule:
    def __init__(self):
        self.resume()

    def resume(self) -> None:
        self._paused, self._at, self._files = False, None, 0

    def pause(self) -> None:
        self.resume()
        self._paused = True

    def after(self, files: int) -> None:
        self.resume()
        self._files = files

    def at(self, when: datetime) -> None:
        self.resume()
        self._at = when

    def file_finished(self) -> None:
        if self._files:
            self._files -= 1
            if not self._files:
                self.pause()

    def blocks(self, now: datetime) -> bool:
        if self._at and now >= self._at:
            self.pause()
        return self._paused

    def describe(self) -> str:
        if self._paused:
            return "Paused"
        if self._at:
            return f"Pauses at {self._at:%H:%M}"
        if self._files:
            return "Pauses after this file" if self._files == 1 else f"Pauses after {self._files} files"
        return ""
