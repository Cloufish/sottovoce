"""Starts the app. A second start brings the first one's window forward."""

import ctypes
import getpass
import os
import sys

from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from . import autostart
from . import settings as settings_module
from .controller import Controller
from .ui.main_window import APP_NAME, MainWindow
from .ui.style import icon


def _already_running(name: str, show: bool) -> bool:
    socket = QLocalSocket()
    socket.connectToServer(name)
    if not socket.waitForConnected(500):
        return False
    if show:
        socket.write(b"show")
        socket.waitForBytesWritten(500)
    socket.disconnectFromServer()
    return True


def main() -> int:
    minimized = "--minimized" in sys.argv[1:]
    # Without this, Windows groups the window under Python in the taskbar.
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("whisperx-transcriber")
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(icon())
    app.setQuitOnLastWindowClosed(False)

    name = f"whisperx-transcriber-{getpass.getuser()}"
    if _already_running(name, show=not minimized):
        return 0
    server = QLocalServer()
    server.listen(name)
    autostart.adopt_old_name()

    path = settings_module.config_dir() / "settings.json"
    settings, warning = settings_module.load(path)
    controller = Controller(settings, path, settings_module.data_dir())
    window = MainWindow(controller, warning)
    window.settings_page.load_distributions()

    def second_start():
        socket = server.nextPendingConnection()
        socket.readyRead.connect(window.bring_forward)
        socket.disconnected.connect(socket.deleteLater)

    server.newConnection.connect(second_start)
    app.commitDataRequest.connect(lambda manager: window.prepare_to_quit())  # logging off
    window.tray.show()
    if not minimized:
        window.show()
    controller.start()
    code = app.exec()
    # Don't wait for a scan of a slow network share. It has nothing to save.
    os._exit(code)


if __name__ == "__main__":
    sys.exit(main())
