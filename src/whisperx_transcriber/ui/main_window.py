"""The window and the tray icon."""

import copy
from datetime import datetime, timedelta

from PySide6.QtCore import QEvent, Qt, QTime
from PySide6.QtWidgets import (QApplication, QDialog, QDialogButtonBox, QFrame, QHBoxLayout, QInputDialog, QLabel,
                               QMainWindow, QMenu, QMessageBox, QPushButton, QSystemTrayIcon, QTabWidget, QTimeEdit,
                               QVBoxLayout, QWidget)

from .. import autostart, background, legacy
from ..profiles import Profile, owner_of_folder
from .log_page import LogPage
from .profiles_page import ProfilesPage
from .queue_page import QueuePage
from .settings_page import SettingsPage
from .style import GAP, STATUS_COLOURS, icon, quiet, stylesheet, title

APP_NAME = "WhisperX Transcriber"


class MainWindow(QMainWindow):
    def __init__(self, controller, warning: str | None = None):
        super().__init__()
        self._controller, self._warning = controller, warning
        self._quitting = self._switching = self._asked = False
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(icon())
        self.resize(900, 720)

        self._dot, self._status = QLabel("●"), QLabel()
        self._status.setTextFormat(Qt.TextFormat.PlainText)
        self._gpu = quiet()
        self._gpu.setWordWrap(False)
        self.pause_button = QPushButton("Pause")
        self.pause_menu = QMenu(self)
        self._now = self.pause_menu.addAction("Pause now", controller.pause_now)
        self.pause_menu.addAction("Pause after this file", lambda: controller.pause_after(1))
        self.pause_menu.addAction("Pause after some files…", self._pause_after_files)
        self.pause_menu.addAction("Pause at a time…", self._pause_at_time)
        self.pause_button.setMenu(self.pause_menu)
        self.resume_button = QPushButton("Resume")
        self.resume_button.clicked.connect(controller.resume)
        header = QHBoxLayout()
        header.addWidget(title(APP_NAME))
        header.addSpacing(GAP)
        header.addWidget(self._dot)
        header.addWidget(self._status)
        header.addWidget(self._gpu)
        header.addStretch(1)
        header.addWidget(self.resume_button)
        header.addWidget(self.pause_button)

        self.banner = QFrame()
        self.banner.setObjectName("banner")
        self._banner_text, self.banner_button = QLabel(wordWrap=True), QPushButton()
        self._banner_text.setTextFormat(Qt.TextFormat.PlainText)
        self.banner_button.clicked.connect(lambda: self._banner_action())
        self._banner_action = lambda: None
        row = QHBoxLayout(self.banner)
        row.setContentsMargins(GAP, 8, 8, 8)
        row.addWidget(self._banner_text, 1)
        row.addWidget(self.banner_button)

        self.queue_page = QueuePage(controller)
        self.profiles_page = ProfilesPage(controller)
        self.settings_page = SettingsPage(controller)
        self.pages = QTabWidget()
        for page, name in ((self.queue_page, "Queue"), (self.profiles_page, "Profiles"),
                           (LogPage(controller), "Log"), (self.settings_page, "Settings")):
            self.pages.addTab(page, name)
        self.queue_page.profile_chosen.connect(self._remember_drop_profile)
        self.profiles_page.changed.connect(self.queue_page.show_profiles)

        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(16, GAP, 16, 16)
        layout.setSpacing(GAP)
        layout.addLayout(header)
        layout.addWidget(self.banner)
        layout.addWidget(self.pages, 1)
        self.setCentralWidget(body)
        self.setStyleSheet(stylesheet())

        self.tray = QSystemTrayIcon(icon(), self)
        menu = QMenu(self)
        menu.addAction("Open", self.bring_forward)
        self._tray_pause = menu.addAction("Pause now", self._toggle_pause)
        menu.addSeparator()
        menu.addAction("Quit", self.quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self.bring_forward()
                                    if reason == QSystemTrayIcon.ActivationReason.Trigger else None)

        controller.changed.connect(self._show_status)
        controller.environment_changed.connect(self._environment_changed)
        self._show_status()

    # --- status ----------------------------------------------------------

    def _show_status(self) -> None:
        state, text = self._controller.status()
        self._dot.setStyleSheet(f"color: {STATUS_COLOURS[state]};")
        self._status.setText(text if len(text) < 60 else text[:57] + "…")
        self._status.setToolTip(text)
        gpu = next((c.detail for c in self._controller.checks if c.key == "gpu" and c.ok), "")
        self._gpu.setText(f"· {gpu}" if gpu else "")
        pausing = bool(self._controller.pause.describe())
        paused = state == "paused"
        self.resume_button.setText("Resume" if paused else "Cancel pause")
        self.resume_button.setVisible(pausing)
        self.pause_button.setVisible(not paused)
        self._tray_pause.setText("Resume" if paused else "Pause now")
        running = self._controller.queue.running
        self.tray.setToolTip(f"{APP_NAME}: {text}" + (f"\n{running.path[-60:]}" if running else ""))
        self._show_banner(state, text)

    def _show_banner(self, state: str, text: str) -> None:
        if state == "old":
            self._banner("Your earlier WhisperX watcher is still on. This app waits, so that the two don't use the "
                         "GPU at the same time.", "Switch over…", self._offer_switch)
            self.banner_button.setEnabled(not self._switching)
        elif state == "problem":
            missing = ", ".join(c.title for c in self._controller.checks if not c.ok)
            self._banner(f"Transcription is off. Not ready: {missing}." if missing else f"Transcription is off. {text}",
                         "Open settings", lambda: self.pages.setCurrentWidget(self.settings_page))
        elif self._warning:
            self._banner(self._warning, "Dismiss", self._dismiss_warning)
        else:
            self.banner.hide()

    def _banner(self, text: str, button: str, action) -> None:
        self._banner_text.setText(text)
        self.banner_button.setText(button)
        self.banner_button.setEnabled(True)
        self._banner_action = action
        self.banner.show()

    def _dismiss_warning(self) -> None:
        self._warning = None
        self._show_status()

    def _environment_changed(self) -> None:
        self._show_status()
        if self._controller.legacy_active() and not self._controller.settings.legacy_declined and not self._asked:
            self._asked = True
            self._offer_switch()

    def warn(self, text: str) -> None:
        QMessageBox.warning(self, APP_NAME, text)

    # --- taking over from the old watcher --------------------------------

    def ask_switch(self) -> bool:
        box = QMessageBox(QMessageBox.Icon.Question, APP_NAME, "Switch over from your earlier WhisperX watcher?",
                          parent=self)
        box.setInformativeText(
            f"This app then does its work:\n\n"
            f"•  Its folders and languages become profiles here.\n"
            f"•  The task “{self._controller.old.task}” is turned off, and the running watcher stops. A file it is "
            f"working on starts again here.\n"
            f"•  This app starts when you log on.\n\n"
            f"The original scripts stay as they are, and the task can be turned on again in Task Scheduler.")
        switch = box.addButton("Switch over", QMessageBox.ButtonRole.AcceptRole)
        later = box.addButton("Not now", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(switch)
        box.setEscapeButton(later)
        self.bring_forward()
        box.exec()
        return box.clickedButton() is switch

    def _offer_switch(self) -> None:
        settings, old = self._controller.settings, self._controller.old
        if not self.ask_switch():
            settings.legacy_declined = True
            self._controller.save_settings()
            return
        self._switching = True
        self._show_status()

        def work():
            imported = legacy.read_profiles(old)  # first: if this fails, nothing has changed
            legacy.switch_off(old)
            return imported

        def done(result, error):
            self._switching = False
            if error:
                self.warn(f"The switch-over didn't finish.\n\n{error}")
            else:
                profiles, notes = result
                self._add_profiles(profiles)
                settings.start_at_logon = True
                autostart.set_enabled(True)
                self.settings_page.show_logon()
                self._controller.save_settings()
                self.profiles_page.reload()
                self.queue_page.show_profiles()
                if notes:
                    self.warn("Switched over, with a few things to check:\n\n" + "\n".join(notes))
            self._controller.check_environment()

        background.run(work, done)

    def _add_profiles(self, imported: list[Profile]) -> None:
        """Keep profiles made by hand; add what they don't cover yet."""
        profiles = self._controller.settings.profiles
        for new in copy.deepcopy(imported):
            new.folders = [f for f in new.folders if owner_of_folder(f, profiles) is None]
            same = next((p for p in profiles if p.name == new.name and p.language == new.language), None)
            if same:
                same.folders += new.folders
            elif new.folders:
                while any(p.name == new.name for p in profiles):
                    new.name += " (imported)"
                profiles.append(new)

    # --- pausing ---------------------------------------------------------

    def _toggle_pause(self) -> None:
        if self._controller.status()[0] == "paused":
            self._controller.resume()
        else:
            self._controller.pause_now()

    def _pause_after_files(self) -> None:
        count, ok = QInputDialog.getInt(self, "Pause after some files", "Pause after this many files:", 5, 1, 9999)
        if ok:
            self._controller.pause_after(count)

    def _pause_at_time(self) -> None:
        dialog = QDialog(self, windowTitle="Pause at a time")
        edit = QTimeEdit(QTime.currentTime().addSecs(3600))
        edit.setDisplayFormat("HH:mm")
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("No new file starts after this time. The one in progress is finished."))
        layout.addWidget(edit)
        layout.addWidget(buttons)
        if dialog.exec():
            self._controller.pause_at(next_time(edit.time().hour(), edit.time().minute(), datetime.now()))

    # --- window and tray -------------------------------------------------

    def _remember_drop_profile(self, name: str) -> None:
        self._controller.settings.drop_profile = name
        self._controller.save_settings()

    def bring_forward(self) -> None:
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()

    def quit(self) -> None:
        if self.settings_page.setup.running():
            answer = QMessageBox.question(self, APP_NAME, "The speech model is still being set up. Quit and stop the setup?")
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.prepare_to_quit()
        QApplication.quit()

    def prepare_to_quit(self) -> None:
        self._quitting = True
        self.settings_page.setup.stop()
        self.tray.hide()
        self._controller.shutdown()

    def closeEvent(self, event) -> None:
        if self._quitting:
            event.accept()
            return
        event.ignore()
        self.hide()
        settings = self._controller.settings
        if not settings.tray_hint_shown:
            settings.tray_hint_shown = True
            self._controller.save_settings()
            self.tray.showMessage(APP_NAME, "Still running here. To quit, right-click this icon.", icon())

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.ApplicationPaletteChange:  # Windows went light or dark
            self.setStyleSheet(stylesheet())


def next_time(hour: int, minute: int, now: datetime) -> datetime:
    when = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return when if when > now else when + timedelta(days=1)
