import os
import subprocess
import sys
import time

QUIT_DURING_A_SCAN = """
import getpass, sys, time
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from whisperx_transcriber import __main__ as main, autostart, controller
autostart.adopt_old_name = lambda: None  # never touch the real logon setting
getpass.getuser = lambda: "whisperx-transcriber-test"
controller.scan = lambda profiles: time.sleep(60)
controller.Controller.check_environment = lambda self: None
real = QApplication.exec
QApplication.exec = lambda *a: (QTimer.singleShot(300, QApplication.quit), real())[1]
"""


def test_quitting_ends_the_process_even_during_a_scan(tmp_path):
    script = QUIT_DURING_A_SCAN + "\nsys.exit(main.main())"
    began = time.time()
    done = subprocess.run([sys.executable, "-c", script], timeout=20, capture_output=True, text=True,
                          env={**os.environ, "APPDATA": str(tmp_path), "LOCALAPPDATA": str(tmp_path)})
    assert done.returncode == 0, done.stderr
    assert time.time() - began < 15
