"""The app's end of the worker: starts it in WSL and passes messages."""

import json
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, Signal

from . import models, wsl

_START = r'env="${1/#\~/$HOME}"; exec "$env/bin/python" -m whisperx_transcriber.worker.main "$2"'


def command(settings, model: str) -> list[str]:
    source = str(Path(__file__).resolve().parent.parent)
    env_path = settings.cohere_env_path if model == models.COHERE else settings.env_path
    return wsl.command(["bash", "-c", _START, "_", env_path, model], settings.distro, cwd=source)


class WorkerClient(QObject):
    ready = Signal()
    event = Signal(dict)
    died = Signal(bool, str)  # whether it had been ready, and its last words

    def __init__(self, output_file: Path, parent=None):
        super().__init__(parent)
        self._output_file = output_file
        self._process: QProcess | None = None
        self._buffer = b""
        self._errors = b""
        self.is_ready = False

    def running(self) -> bool:
        return self._process is not None

    def start(self, args: list[str]) -> None:
        self._buffer = self._errors = b""
        self.is_ready = False
        self._output_file.parent.mkdir(parents=True, exist_ok=True)
        self._output_file.write_bytes(b"")
        process = self._process = QProcess(self)
        environment = QProcessEnvironment.systemEnvironment()
        environment.insert("WSL_UTF8", "1")
        process.setProcessEnvironment(environment)

        def current(handler):
            """Ignore what a process that was stopped still has to say."""
            return lambda *args: handler(*args) if self._process is process else None

        process.readyReadStandardOutput.connect(current(self._read))
        process.readyReadStandardError.connect(current(self._read_errors))
        process.finished.connect(current(lambda *_: self._finished()))
        process.errorOccurred.connect(current(self._error))
        process.start(args[0], args[1:])

    def send(self, message: dict) -> None:
        if self._process:
            self._process.write((json.dumps(message) + "\n").encode())

    def stop(self) -> None:
        """End the worker. It stops at once when its input closes."""
        process, self._process, self.is_ready = self._process, None, False
        if process is None:
            return
        process.closeWriteChannel()
        if not process.waitForFinished(2000):
            process.kill()
            process.waitForFinished(1000)
        process.deleteLater()

    def _read(self) -> None:
        self._buffer += bytes(self._process.readAllStandardOutput())
        *lines, self._buffer = self._buffer.split(b"\n")
        for line in lines:
            try:
                message = json.loads(line)
                kind = message["event"]
            except (ValueError, KeyError, TypeError):
                continue  # not ours, e.g. a notice from WSL
            if kind == "ready":
                self.is_ready = True
                self.ready.emit()
            else:
                self.event.emit(message)
            if self._process is None:  # a listener stopped the worker
                return

    def _read_errors(self) -> None:
        data = bytes(self._process.readAllStandardError())
        self._errors = (self._errors + data)[-4000:]
        with open(self._output_file, "ab") as f:
            f.write(data)

    def _error(self, error) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self._gone(self._process.errorString())

    def _finished(self) -> None:
        self._read()
        if self._process is None:
            return
        self._read_errors()
        lines = [x.strip() for x in self._errors.decode("utf-8", "replace").splitlines() if x.strip()]
        self._gone(lines[-1] if lines else "no error message")

    def _gone(self, reason: str) -> None:
        process, self._process = self._process, None
        was_ready, self.is_ready = self.is_ready, False
        process.deleteLater()
        self.died.emit(was_ready, reason)
