"""The main page: the running file, a place to drop files, and lists of the others."""

import ntpath
import subprocess

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileDialog, QHBoxLayout, QHeaderView, QLabel,
                               QMessageBox, QPushButton, QStyle, QStyledItemDelegate, QTabBar, QVBoxLayout, QWidget)

from ..scanner import MEDIA_EXTENSIONS
from .screen import Screen, parse
from .style import GAP, HintTable, flag, quiet, theme

AUTO = "Auto-detect"
DROP, RELEASE = "Drop files or folders here, or click to choose", "Drop to transcribe"
STAGES = {"Aligning": "Timing the words"}
EMPTY = {"waiting": "Nothing is waiting. New files in watched folders are added by themselves.",
         "done": "Files you transcribe are listed here until you quit.",
         "failed": "Nothing has failed. Files that fail or that you cancel are listed here, with a way to retry."}


def show_in_explorer(path: str) -> None:
    subprocess.Popen(f'explorer /select,"{path}"')


def replace_question(parent, paths: list[str]) -> tuple[QMessageBox, QPushButton]:
    one = len(paths) == 1
    box = QMessageBox(QMessageBox.Icon.Question, "Subtitles already exist",
                      f"{ntpath.basename(paths[0])} already has subtitles." if one else
                      f"{len(paths)} of these files already have subtitles.", parent=parent)
    box.setInformativeText("Transcribe anyway? An existing .srt with the same name as the media file is replaced.")
    if not one:
        box.setDetailedText("\n".join(paths))
    replace = box.addButton("Transcribe and replace", QMessageBox.ButtonRole.DestructiveRole)
    skip = box.addButton("Skip" if one else "Skip them", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(skip)
    box.setEscapeButton(skip)
    return box, replace


class JobModel(QAbstractTableModel):
    HEADERS = {"waiting": ("File", "Folder", "Profile", ""), "done": ("File", "Folder", "Result", ""),
               "failed": ("File", "Folder", "Reason", "")}
    ACTIONS = {"waiting": "Cancel", "done": "Open folder", "failed": "Retry"}

    def __init__(self):
        super().__init__()
        self.kind, self.jobs = "waiting", []

    def show(self, kind: str, jobs: list) -> None:
        if kind == self.kind and [j.id for j in jobs] == [j.id for j in self.jobs]:
            if jobs:
                self.dataChanged.emit(self.index(0, 0), self.index(len(jobs) - 1, 3))
            return
        self.beginResetModel()
        self.kind, self.jobs = kind, jobs
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.jobs)

    def columnCount(self, parent=QModelIndex()):
        return 4

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self.HEADERS[self.kind][section]

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        job, column = self.jobs[index.row()], index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            if column == 0:
                return ntpath.basename(job.path)
            if column == 1:
                return ntpath.basename(ntpath.dirname(job.path))
            if column == 2:
                if self.kind == "waiting":
                    return job.profile or AUTO
                return job.message or ("Cancelled" if job.status == "cancelled" else "")
            return self.ACTIONS[self.kind]
        if role == Qt.ItemDataRole.ToolTipRole:
            return job.message if column == 2 and job.message else job.path
        if role == Qt.ItemDataRole.TextAlignmentRole and column == 3:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)


class ActionDelegate(QStyledItemDelegate):
    """The last column: quiet until the pointer is on it."""

    def initStyleOption(self, option, index) -> None:
        super().initStyleOption(option, index)
        over = bool(option.state & QStyle.StateFlag.State_MouseOver)
        option.font.setUnderline(over)
        for role in (option.palette.ColorRole.Text, option.palette.ColorRole.HighlightedText):
            option.palette.setColor(role, QColor(theme().text if over else theme().quiet))


class ResultDelegate(QStyledItemDelegate):
    """Text that reads from the start, unlike a file name."""

    def initStyleOption(self, option, index) -> None:
        super().initStyleOption(option, index)
        option.textElideMode = Qt.TextElideMode.ElideRight


class FileTable(HintTable):
    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        width = self.viewport().width()
        self.setColumnWidth(0, int(width * .32))
        self.setColumnWidth(1, int(width * .22))


class QueuePage(QWidget):
    profile_chosen = Signal(str)

    def __init__(self, controller):
        super().__init__()
        self._controller = controller
        self.setAcceptDrops(True)

        self.screen = Screen()
        self.screen.cancelled.connect(self._cancel_running)
        self._played = None  # the finished file whose subtitles are on the screen

        self.drop_button = QPushButton(DROP)
        self.drop_button.setObjectName("drop")
        self.drop_button.setMinimumHeight(64)
        self.drop_button.clicked.connect(self._choose)
        self.profile_box = QComboBox()
        self.profile_box.setMinimumWidth(230)
        self.profile_box.activated.connect(lambda: self.profile_chosen.emit(self.profile_box.currentText()))
        self.notice = quiet()
        self.notice.hide()

        label = QLabel("&Profile for dropped files")
        label.setBuddy(self.profile_box)
        why = "Files inside a watched folder use that folder's profile."
        label.setToolTip(why)
        self.profile_box.setToolTip(why)
        profile = QVBoxLayout()
        profile.setSpacing(4)
        profile.addWidget(label)
        profile.addWidget(self.profile_box)
        drop_row = QHBoxLayout()
        drop_row.setSpacing(2 * GAP)
        drop_row.addWidget(self.drop_button, 1)
        drop_row.addLayout(profile)

        self.tabs = QTabBar()
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.setAccessibleName("Which files to list")
        self.tabs.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        for name in ("Waiting", "Done", "Failed"):
            self.tabs.addTab(name)
        self.tabs.currentChanged.connect(self.refresh)
        self.retry_all = QPushButton("Retry all")
        self.retry_all.clicked.connect(self._retry_all)
        tab_row = QHBoxLayout()
        tab_row.addWidget(self.tabs, 1)
        tab_row.addWidget(self.retry_all)

        self.model = JobModel()
        self.table = FileTable()
        self.table.setModel(self.model)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(self.fontMetrics().height() + 16)
        self.table.setItemDelegateForColumn(2, ResultDelegate(self.table))
        self.table.setItemDelegateForColumn(3, ActionDelegate(self.table))
        self.table.setMouseTracking(True)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.table.setAccessibleName("Files")
        header = self.table.horizontalHeader()
        header.setHighlightSections(False)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        for column in (0, 1, 3):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(3, self.fontMetrics().horizontalAdvance("Open folder") + 4 * GAP)
        self.table.entered.connect(lambda index: self.table.viewport().setCursor(
            Qt.CursorShape.PointingHandCursor if index.column() == 3 else Qt.CursorShape.ArrowCursor))
        # A click on the last column acts; so does Enter or a double click on the row.
        self.table.clicked.connect(lambda index: self._act(index) if index.column() == 3 else None)
        self.table.activated.connect(lambda index: self._act(index) if index.column() != 3 else None)

        layout = QVBoxLayout(self)
        layout.setSpacing(GAP)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.screen)
        layout.addSpacing(4)
        layout.addLayout(drop_row)
        layout.addWidget(self.notice)
        layout.addSpacing(4)
        layout.addLayout(tab_row)
        layout.addWidget(self.table, 1)

        controller.changed.connect(self.refresh)
        controller.progressed.connect(self._show_running)
        self.show_profiles()
        self.refresh()

    # --- showing ---------------------------------------------------------

    def show_profiles(self) -> None:
        settings = self._controller.settings
        self.profile_box.clear()
        self.profile_box.addItems([p.name for p in settings.profiles] or [AUTO])
        self.profile_box.setCurrentIndex(max(0, self.profile_box.findText(settings.drop_profile)))

    def refresh(self) -> None:
        queue = self._controller.queue
        failed = sorted(queue.finished("failed") + queue.finished("cancelled"), key=lambda j: -j.id)
        lists = [("waiting", queue.waiting()), ("done", queue.finished("done")), ("failed", failed)]
        for i, (name, (_, jobs)) in enumerate(zip(("Waiting", "Done", "Failed"), lists)):
            self.tabs.setTabText(i, f"{name} ({len(jobs):,})")
        self.model.show(*lists[self.tabs.currentIndex()])
        self.table.set_hint(EMPTY[self.model.kind])
        self.retry_all.setVisible(self.tabs.currentIndex() == 2 and len(failed) > 1)
        self._show_running()
        self._play_latest()

    def _play_latest(self) -> None:
        job = next((j for j in self._controller.queue.finished("done") if j.subtitles), None)
        if job is None or job is self._played:
            return
        self._played = job

        def read(text):
            if job is self._played and (cues := parse(text)):
                self.screen.play(job.path, cues)
        self._controller.read_subtitles(job, read)

    def _show_running(self) -> None:
        job, screen = self._controller.queue.running, self.screen
        screen.set_running(job is not None)
        if job is None:
            heading, detail = self._idle_text()
            screen.name.setText(heading)
            screen.name.setToolTip("")
            screen.detail.setText(detail)
            return
        name = ntpath.basename(job.path)
        if job.path != screen.name.toolTip():
            screen.name.setText(name)
            screen.name.setToolTip(job.path)
            screen.bar.set_sound(name)
        screen.detail.setText(f"{ntpath.basename(ntpath.dirname(job.path))}, {job.profile or AUTO}")
        measured = job.stage in ("Transcribing", "Finding speech", "Aligning", "Copying", "Saving")
        screen.stage.setText(STAGES.get(job.stage, job.stage or "Starting") + ("" if measured else "…"))
        screen.percent.setText(f"{job.percent:.0f}%" if measured else "")
        screen.bar.setRange(0, 100 if measured else 0)  # 0 to 0 = busy, no percentage
        screen.bar.setValue(int(job.percent))
        screen.cancel.setEnabled(job.stage != "Cancelling")

    def _idle_text(self) -> tuple[str, str]:
        waiting = len(self._controller.queue.waiting())
        state, text = self._controller.status()
        files = "1 file is" if waiting == 1 else f"{waiting:,} files are"
        if state == "paused":
            return "Paused", f"{files} waiting." if waiting else "New files wait until you resume."
        if waiting:
            return "Nothing is being transcribed", text
        if not any(p.folders for p in self._controller.settings.profiles):
            return "Nothing to transcribe", "Drop a file below, or add a folder to watch on the Profiles page."
        return "Nothing to transcribe", "New files in watched folders start by themselves."

    # --- acting ----------------------------------------------------------

    def _act(self, index) -> None:
        job = self.model.jobs[index.row()]
        if self.model.kind == "waiting":
            self._controller.cancel(job)
        elif self.model.kind == "failed":
            self._controller.retry(job)
        else:
            show_in_explorer(job.path)

    def _retry_all(self) -> None:
        for job in reversed(self.model.jobs):  # oldest first
            self._controller.retry(job)

    def _cancel_running(self) -> None:
        if self._controller.queue.running:
            self._controller.cancel(self._controller.queue.running)

    def _choose(self) -> None:
        patterns = " ".join(f"*{e}" for e in sorted(MEDIA_EXTENSIONS))
        paths, _ = QFileDialog.getOpenFileNames(self, "Choose files to transcribe", "",
                                                f"Audio and video ({patterns});;All files (*)")
        if paths:
            self.take(paths)

    def _highlight(self, on: bool) -> None:
        self.drop_button.setText(RELEASE if on else DROP)
        flag(self.drop_button, "over", on)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.setDropAction(Qt.DropAction.CopyAction)  # never move the user's file
            event.accept()
            self._highlight(True)

    def dragMoveEvent(self, event) -> None:
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()

    def dragLeaveEvent(self, event) -> None:
        self._highlight(False)

    def dropEvent(self, event) -> None:
        self._highlight(False)
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()
        urls = event.mimeData().urls()
        self.take([u.toLocalFile() for u in urls if u.isLocalFile()],
                  [(u.toString(), "not a file on this computer") for u in urls if not u.isLocalFile()])

    def take(self, paths: list[str], skipped=()) -> None:
        profile = self.profile_box.currentText()

        def examined(drop):
            self._show_skipped([*drop.skipped, *skipped])
            self._controller.drop(drop.new, profile)
            if drop.with_subtitles and self.ask_replace(drop.with_subtitles):
                self._controller.drop(drop.with_subtitles, profile, overwrite=True)

        self._controller.examine(paths, examined)

    def ask_replace(self, paths: list[str]) -> bool:
        box, replace = replace_question(self, paths)
        box.exec()
        return box.clickedButton() is replace

    def _show_skipped(self, skipped) -> None:
        self.notice.setVisible(bool(skipped))
        if skipped:
            name, why = ntpath.basename(skipped[0][0].rstrip("/\\")), skipped[0][1]
            more = f", and {len(skipped) - 1} more" if len(skipped) > 1 else ""
            self.notice.setText(f"Skipped {name}: {why}{more}.")
            self.notice.setToolTip("\n".join(f"{path}: {reason}" for path, reason in skipped))
