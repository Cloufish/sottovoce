"""Runs slow work (disk, network, WSL) off the window's thread."""

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal, Slot

_live = set()  # keeps calls alive until they are delivered


class _Call(QObject):
    finished = Signal(object, object)

    def __init__(self, done):
        super().__init__()
        self._done = done
        self.finished.connect(self._deliver, Qt.ConnectionType.QueuedConnection)
        _live.add(self)

    @Slot(object, object)
    def _deliver(self, result, error):
        _live.discard(self)
        self._done(result, error)


class _Work(QRunnable):
    def __init__(self, work, call):
        super().__init__()
        self._work, self._call = work, call

    def run(self):
        try:
            result, error = self._work(), None
        except Exception as problem:
            result, error = None, problem
        self._call.finished.emit(result, error)


def run(work, done) -> None:
    """Call work() on another thread, then done(result, error) on this one."""
    QThreadPool.globalInstance().start(_Work(work, _Call(done)))
