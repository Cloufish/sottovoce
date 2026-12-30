"""Runs the app: scans folders, feeds the worker one file at a time, and
deals with what comes back. The window only shows this and calls it."""

import copy
import ntpath
import os
import shutil
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, QThreadPool, QTimer, Signal

from . import background, environment, legacy, models, settings as settings_module, worker_client, wsl
from .drops import examine
from .history import History
from .jobqueue import Job, JobQueue, PauseRule
from .logs import DailyLog
from .profiles import profile_for
from .record import Record
from .scanner import extended, scan
from .worker.srt import write_srt

MAX_ATTEMPTS = 2
MAX_FAILED_STARTS = 3
# Crashes without a success in between. By then it isn't the files' fault.
MAX_CRASHES = 4


class _CopyStopped(Exception):
    pass


def _mount(point: str, distro: str) -> bool:
    return wsl.run(["mount", point], distro, root=True).code == 0


class Controller(QObject):
    changed = Signal()              # the queue or the status
    progressed = Signal()           # only the running file's progress
    environment_changed = Signal()  # the checks, or the old watcher
    scanned = Signal()
    logged = Signal(str)

    def __init__(self, settings, settings_path: Path, data_dir: Path, *, worker_command=worker_client.command,
                 check_environment=environment.check, find_legacy=legacy.find, mount=_mount, idle_ms=None):
        super().__init__()
        self.settings, self._settings_path, self._data = settings, settings_path, data_dir
        self._worker_command, self._check, self._find_legacy = worker_command, check_environment, find_legacy
        self._mount, self._idle_ms = mount, idle_ms

        self.queue = JobQueue()
        self.pause = PauseRule()
        self.log = DailyLog(data_dir / "logs")
        self.record = Record(data_dir / "transcribed.txt")
        self.history = History(data_dir / "history.json")
        for entry in self.history.entries():
            self.queue.add_finished(entry.path, entry.kind, entry.reason)
        self.checks: list[environment.Check] = []
        self.old: legacy.Legacy | None = None
        self.unavailable: list[str] = []
        self._checked = self._closed = False
        self._checked_for = None  # what the latest check looked at
        self._scanning = False
        self._worker_problem, self._failed_starts, self._crashes = "", 0, 0
        # What the running file is up to. A new object per attempt, so late
        # results of an abandoned attempt can be told apart and ignored.
        self._run: object | None = None
        self._outgoing: str | None = None  # path to send once the worker is ready
        self._with_worker = False
        self._started_with: list[str] = []  # the worker's command line
        self._mount_tried = False
        self._copy: Path | None = None

        self._worker = worker_client.WorkerClient(data_dir / "logs" / "worker-output.txt", self)
        self._worker.ready.connect(self._on_ready)
        self._worker.event.connect(self._on_event)
        self._worker.died.connect(self._on_died)
        self._scan_timer = QTimer(self, timeout=self.scan_now)
        self._tick_timer = QTimer(self, interval=5000, timeout=self._tick)
        self._idle_timer = QTimer(self, singleShot=True, timeout=self._idle)

    # --- starting and stopping -------------------------------------------

    def start(self) -> None:
        shutil.rmtree(self._data / "copies", ignore_errors=True)  # left by a crash
        self._write_log("App started")
        self._apply_intervals()
        self._scan_timer.start()
        self._tick_timer.start()
        self.check_environment()
        self.scan_now()

    def shutdown(self) -> None:
        self._closed, self._run = True, None
        for timer in (self._scan_timer, self._tick_timer, self._idle_timer):
            timer.stop()
        self._worker.stop()
        QThreadPool.globalInstance().waitForDone(3000)
        shutil.rmtree(self._data / "copies", ignore_errors=True)

    def _apply_intervals(self) -> None:
        self._scan_timer.setInterval(self.settings.scan_minutes * 60_000)
        self._idle_timer.setInterval(self._idle_ms or self.settings.idle_minutes * 60_000)

    def save_settings(self) -> None:
        settings_module.save(self.settings, self._settings_path)
        self._apply_intervals()
        if self._checked_for not in (None, self._environment()):
            self.check_environment()
        self.scan_now()

    def _background(self, work, done) -> None:
        background.run(work, lambda result, error: None if self._closed else done(result, error))

    def _write_log(self, message: str) -> None:
        self.logged.emit(self.log.write(message))

    # --- status ----------------------------------------------------------

    def legacy_active(self) -> bool:
        return self.old is not None and self.old.active

    def worker_running(self) -> bool:
        return self._worker.running()

    def status(self) -> tuple[str, str]:
        """(checking | problem | old | paused | busy | ready, text to show)"""
        if not self._checked:
            return "checking", "Checking the speech model…"
        if not environment.ready(self.checks):
            return "problem", "The speech model isn't ready"
        if self._worker_problem:
            return "problem", f"The speech model keeps stopping: {self._worker_problem}"
        if self.legacy_active():
            return "old", "Waiting: the old watcher is still on"
        if self.pause.blocks(datetime.now()) and not self.queue.running:
            return "paused", "Paused"
        note = self.pause.describe()
        if self.queue.running:
            return "busy", note or "Transcribing"
        return "ready", note or ("Looking for new files…" if self._scanning else "Ready")

    # --- environment and the old watcher ---------------------------------

    def _environment(self) -> tuple[str, dict[str, str]]:
        return self.settings.distro, models.needed(self.settings)

    def check_environment(self) -> None:
        self._checked, self._worker_problem, self._failed_starts, self._crashes = False, "", 0, 0
        self.environment_changed.emit()
        self.changed.emit()
        self._checked_for = distro, envs = self._environment()

        def done(result, error):
            if self._checked_for != (distro, envs):
                return  # the settings changed, and another check is under way
            was_active = self.legacy_active()
            self._checked = True
            self.checks, self.old = result or ([environment.Check("wsl", "WSL", False, str(error))], self.old)
            if self.legacy_active():
                self.queue.sync_watched([])
            elif was_active:
                self.scan_now()
            self.environment_changed.emit()
            self.changed.emit()
            self._pump()

        self._background(lambda: (self._check(distro, envs), self._find_legacy()), done)

    # --- scanning --------------------------------------------------------

    def scan_now(self) -> None:
        """Does nothing during a scan: starting over each time would mean that
        a scan slower than the interval never gets anywhere."""
        if self._scanning:
            return
        self._scanning = True
        profiles = copy.deepcopy(self.settings.profiles)
        self.changed.emit()

        def done(result, error):
            self._scanning = False
            if self.settings.profiles != profiles:  # changed meanwhile
                self.scan_now()
                return
            if error:
                self._write_log(f"Scan failed ({error}); trying again at the next one")
            else:
                self._scan_done(result)
            self.changed.emit()
            self.scanned.emit()

        self._background(lambda: scan(profiles), done)

    def _scan_done(self, result) -> None:
        for folder in result.unavailable:
            if folder not in self.unavailable:
                self._write_log(f"{folder} is not available; waiting for it")
        for folder in self.unavailable:
            if folder not in result.unavailable:
                self._write_log(f"{folder} is back")
        self.unavailable = result.unavailable
        now = time.time()
        self.queue.sync_watched([] if self.legacy_active() else
                                [f for f in result.files if self.history.allows(f.path, f.mtime, now)])
        self.changed.emit()
        self._pump()

    # --- what the user asks for ------------------------------------------

    def examine(self, paths: list[str], done) -> None:
        """Look at dropped paths, then call done(Drop)."""
        self._background(lambda: examine(paths), lambda result, error: result and done(result))

    def read_subtitles(self, job: Job, done) -> None:
        """Call done(text) with a finished file's .srt, or "" if it is gone."""
        def read():
            with open(extended(job.subtitles), encoding="utf-8", errors="replace") as file:
                return file.read()
        self._background(read, lambda text, error: done(text or ""))

    def drop(self, paths: list[str], profile_name: str, overwrite: bool = False) -> None:
        chosen = next((p for p in self.settings.profiles if p.name == profile_name), None)
        for path in paths:
            profile = profile_for(path, self.settings.profiles) or chosen
            self.queue.add_dropped(path, profile.name if profile else "",
                                   profile.language if profile else None, overwrite)
        self.changed.emit()
        self._pump()

    def cancel(self, job: Job) -> None:
        if job.status not in ("waiting", "running"):
            return  # it finished while the click was on its way
        if job is not self.queue.running:
            self.queue.cancel(job)
            self._remember(job, "cancelled", "")
        elif self._with_worker:
            job.stage = "Cancelling"
            self._worker.send({"cmd": "cancel", "id": job.id})
        else:
            self._cancelled(job)
        self.changed.emit()

    def retry(self, job: Job) -> None:
        self.queue.retry(job)
        self.changed.emit()
        self._pump()

    def pause_now(self) -> None:
        """Stop at once, put the running file back and free the GPU."""
        self.pause.pause()
        job, self._run = self.queue.running, None
        self._worker.stop()
        self._with_worker, self._outgoing = False, None
        if job:
            self._discard_copy()
            self.queue.requeue(job)
        self.changed.emit()

    def pause_after(self, files: int) -> None:
        if self.queue.running or files > 1:
            self.pause.after(files)
        else:
            self.pause.pause()
        self.changed.emit()

    def pause_at(self, when: datetime) -> None:
        self.pause.at(when)
        self.changed.emit()

    def resume(self) -> None:
        self.pause.resume()
        self.changed.emit()
        self._pump()

    # --- one file at a time ----------------------------------------------

    def _tick(self) -> None:
        if self.pause.describe():
            self.changed.emit()
        self._pump()

    def _pump(self) -> None:
        if self._closed or self.queue.running:
            return
        job = self.queue.next() if self.status()[0] == "ready" else None
        if job is None:
            if self._worker.running() and not self._idle_timer.isActive():
                self._idle_timer.start()
            return
        self._idle_timer.stop()
        self._mount_tried, self._run = False, object()
        self._send(job.path)
        self.changed.emit()

    def _idle(self) -> None:
        if not self.queue.running and self._worker.running():
            self._worker.stop()
            self._write_log("Speech model closed while there is nothing to do; the GPU is free")

    def _send(self, path: str) -> None:
        job = self.queue.running
        job.model = models.model_for(job.language, self.settings.model)
        command = self._worker_command(self.settings, job.model)
        if self._worker.running() and command != self._started_with:
            self._worker.stop()  # it has the other model
        if self._worker.is_ready:
            self._outgoing, self._with_worker = None, True
            # A copy's folder is ours, so nothing there is worth protecting.
            self._worker.send({"cmd": "transcribe", "id": job.id, "path": path, "language": job.language,
                               "overwrite": job.overwrite or self._copy is not None})
            return
        self._outgoing = path
        if not self._worker.running():
            job.stage = f"Starting {models.TITLES[job.model]}"
            self._start_worker(command)

    def _start_worker(self, command: list[str]) -> None:
        self._started_with = command
        self._worker.start(command)

    def _on_ready(self) -> None:
        self._failed_starts = 0
        if self.queue.running and self._outgoing:
            self._send(self._outgoing)

    def _on_died(self, was_ready: bool, reason: str) -> None:
        self._write_log(f"The speech model stopped unexpectedly: {reason}")
        job, self._with_worker = self.queue.running, False
        if not was_ready:
            self._failed_starts += 1
            if self._failed_starts >= MAX_FAILED_STARTS:
                self._worker_problem = reason
                if job:
                    self._abandon(job)
                    self.queue.requeue(job)
            elif job and self._outgoing:
                self._start_worker(self._started_with)
        elif job and self._run:
            job.attempts += 1
            self._crashes += 1
            if self._crashes >= MAX_CRASHES:
                self._worker_problem = reason
            if job.attempts < MAX_ATTEMPTS:
                self._abandon(job)
                self.queue.requeue(job)
            else:
                self._failed(job, f"{models.TITLES[job.model]} stopped unexpectedly: {reason}")
        self.changed.emit()
        self._pump()

    def _on_event(self, event: dict) -> None:
        job = self.queue.running
        if job is None or event.get("id") != job.id:
            return
        kind = event["event"]
        if kind == "progress":
            if job.stage != "Cancelling":
                job.stage, job.percent = event["stage"], event["percent"]
            self.progressed.emit()
            return
        if kind == "loading":
            job.stage = "Loading the model"
            self.progressed.emit()
            return
        if kind == "started":
            track = event["track"]
            self._write_log(f"Transcribing [{job.language or 'auto'}] with {models.TITLES[job.model]}: {job.path}" + (
                f" (audio track {track + 1}, {event['track_language']})" if track is not None else ""))
            return
        self._with_worker = False
        if kind == "done":
            self._transcribed(job, event)
        elif kind == "failed":
            if event["missing"] and self._copy is None:
                self._look_again(job)
            else:
                self._failed(job, event["reason"])
        elif kind == "cancelled":
            self._cancelled(job)
        elif kind == "unreachable":
            self._fetch(job, event["mount_point"])
        elif kind == "skipped":
            self._skipped(job)
        self.changed.emit()
        self._pump()

    # --- how a file ends -------------------------------------------------

    def _abandon(self, job: Job) -> None:
        self._run = self._outgoing = None
        self._discard_copy()

    def _remember(self, job: Job, kind: str, reason: str) -> None:
        """Keep a scan from bringing the file back. Other files don't need it."""
        if profile_for(job.path, self.settings.profiles):
            try:
                mtime = job.mtime or os.path.getmtime(extended(job.path))
            except OSError:
                mtime = 0
            self.history.record(job.path, mtime, kind, reason, time.time())

    def _failed(self, job: Job, reason: str, remember: bool = True) -> None:
        self._write_log(f"  FAILED: {job.path}: {reason}")
        self._abandon(job)
        self.queue.finish(job, "failed", reason)
        if remember:
            self._remember(job, "failed", reason)
        self.pause.file_finished()

    def _cancelled(self, job: Job) -> None:
        self._write_log(f"  cancelled: {job.path}")
        self._abandon(job)
        self.queue.finish(job, "cancelled")
        self._remember(job, "cancelled", "")

    def _skipped(self, job: Job) -> None:
        self._abandon(job)
        if job.source == "dropped":
            self.queue.finish(job, "done", "Skipped: it already has subtitles")
        else:
            self.queue.discard_running()

    def _transcribed(self, job: Job, event: dict) -> None:
        text = event.get("unsaved")
        if self._copy is None and text is None:
            self._succeeded(job, event, None)
            return
        run, job.stage = self._run, "Saving"
        finished = self._copy.with_suffix(".srt") if self._copy else None

        def work():
            content = text if text is not None else finished.read_text(encoding="utf-8")
            return self._save_beside(content, job.path, job.overwrite)

        def done(result, error):
            if self._run is not run:
                return
            if error:
                self._failed(job, str(error))
            elif result == "exists":
                self._skipped(job)
            else:
                self._succeeded(job, event, result)
            self.changed.emit()
            self._pump()

        self._background(work, done)

    def _save_beside(self, text: str, media: str, overwrite: bool) -> str | None:
        """None if saved, "exists", or the path it was rescued to."""
        target = ntpath.splitext(media)[0] + ".srt"
        if os.path.exists(extended(target)) and not overwrite:
            return "exists"
        try:
            write_srt(extended(target), text)
            return None
        except OSError as error:
            self.log.write(f"  could not write {target}: {error}")
        folder = self._data / "rescued"
        folder.mkdir(parents=True, exist_ok=True)
        stem, number = ntpath.basename(target)[:-4], 1
        while (kept := folder / (f"{stem}.srt" if number == 1 else f"{stem} ({number}).srt")).exists():
            number += 1
        write_srt(str(kept), text)
        return str(kept)

    def _succeeded(self, job: Job, event: dict, rescued: str | None) -> None:
        count, minutes = event["subtitles"], event["seconds"] / 60
        message = f"{count} subtitles, {minutes:.1f} min of audio" if count else "No speech found"
        message += f", {models.TITLES[job.model]}"
        if count and not event["aligned"]:
            message += ", less exact timing"
        if rescued:
            message = f"The folder can't be written to. Saved as {rescued}"
        self._write_log(f"  saved {count} subtitles, {minutes:.1f} min of audio in {event['took'] / 60:.1f} min"
                        + (f" as {rescued}" if rescued else "")
                        + (f", detected language: {event['language']}" if event["language"] != job.language else ""))
        try:
            self.record.add(datetime.now(), models.TITLES[job.model], event["language"],
                            rescued or ntpath.splitext(job.path)[0] + ".srt")
        except OSError as error:
            self._write_log(f"  {self.record.file} could not be written: {error}")
        if count:
            job.subtitles = rescued or ntpath.splitext(job.path)[0] + ".srt"
        self._abandon(job)
        self.queue.finish(job, "done", message)
        if rescued:  # nothing beside the file tells the next scan it is done
            self._remember(job, "cancelled", message)
        else:
            self.history.forget(job.path)
        self._crashes = 0
        self.pause.file_finished()

    # --- files WSL can't reach -------------------------------------------

    def _fetch(self, job: Job, mount_point: str | None) -> None:
        run = self._run
        if mount_point and not self._mount_tried:
            self._mount_tried = True
            job.stage = f"Mounting {mount_point}"

            def mounted(ok, error):
                if self._run is not run:
                    return
                if ok:
                    self._write_log(f"Mounted {mount_point}")
                    self._send(job.path)
                else:
                    self._start_copy(job)

            self._background(lambda: self._mount(mount_point, self.settings.distro), mounted)
        else:
            self._start_copy(job)

    def _look_again(self, job: Job) -> None:
        """WSL doesn't see the file. If Windows does, WSL has lost the share,
        and a copy gets around that. If not, the file or its drive is gone;
        the file isn't at fault, so the next scan may bring it back."""
        run, job.stage = self._run, "Looking for the file"

        def looked(exists, error):
            if self._run is not run:
                return
            if exists:
                self._start_copy(job)
            else:
                self._failed(job, "The file can't be found. Its drive or network share may be offline.",
                             remember=False)
            self.changed.emit()
            self._pump()

        self._background(lambda: os.path.isfile(extended(job.path)), looked)

    def _start_copy(self, job: Job) -> None:
        run, job.stage, job.percent = self._run, "Copying", 0.0
        folder = self._data / "copies" / f"{job.id}-{time.monotonic_ns()}"
        self._copy = folder / ntpath.basename(job.path)

        def copied(result, error):
            if self._run is not run:
                shutil.rmtree(folder, ignore_errors=True)
            elif error:
                self._failed(job, f"Could not copy the file: {error}")
                self.changed.emit()
                self._pump()
            else:
                self._send(str(folder / ntpath.basename(job.path)))

        self._background(lambda: self._copy_file(job, folder, run), copied)

    def _copy_file(self, job: Job, folder: Path, run) -> None:
        size = os.path.getsize(extended(job.path))
        folder.mkdir(parents=True)
        if shutil.disk_usage(folder).free < size + 500_000_000:
            raise OSError(f"it needs {size / 1e9:.1f} GB, which is more than C: has free")
        copied = 0
        target = extended(str(folder / ntpath.basename(job.path)))
        with open(extended(job.path), "rb") as source, open(target, "wb") as destination:
            while chunk := source.read(4 << 20):
                if self._run is not run or self._closed:
                    raise _CopyStopped
                destination.write(chunk)
                copied += len(chunk)
                job.percent = 100 * copied / max(size, 1)
                self.progressed.emit()

    def _discard_copy(self) -> None:
        if self._copy:
            folder, self._copy = self._copy.parent, None
            background.run(lambda: shutil.rmtree(folder, ignore_errors=True), lambda result, error: None)
