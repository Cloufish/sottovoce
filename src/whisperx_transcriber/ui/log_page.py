"""Today's log."""

import os

from PySide6.QtWidgets import QHBoxLayout, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from .style import quiet


class LogPage(QWidget):
    def __init__(self, controller):
        super().__init__()
        self._text = QPlainTextEdit(controller.log.today().rstrip("\n"))
        self._text.setReadOnly(True)
        self._text.setMaximumBlockCount(5000)
        self._text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self._text.setAccessibleName("Today's log")
        folder = controller.log.folder
        button = QPushButton("Open log folder")
        button.clicked.connect(lambda: (folder.mkdir(parents=True, exist_ok=True), os.startfile(folder)))
        row = QHBoxLayout()
        made = QPushButton("Open list of transcribed files")
        made.setToolTip("Every file this app transcribed, with the date and the speech model")
        made.clicked.connect(lambda: (controller.record.create(), os.startfile(controller.record.file)))
        row.addWidget(quiet("Logs are kept for 30 days. The list is kept for good."), 1)
        row.addWidget(made)
        row.addWidget(button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._text, 1)
        layout.addLayout(row)
        controller.logged.connect(self._text.appendPlainText)
        self._text.moveCursor(self._text.textCursor().MoveOperation.End)
