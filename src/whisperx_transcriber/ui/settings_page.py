"""Settings, and the check of the speech models with their setup."""

import re

from PySide6.QtCore import QObject, QProcess, QSize, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget)

from .. import autostart, background, environment, languages, models, wsl
from ..settings import Settings
from .style import GAP, LOOKS, form, primary, quiet, swatch, theme, title

DEFAULT_DISTRO = "WSL's default"


class Setup(QObject):
    """Runs the setup steps one after another."""

    output = Signal(str)
    finished = Signal(bool)

    def __init__(self, parent):
        super().__init__(parent)
        self._process = None

    def running(self) -> bool:
        return self._process is not None

    def start(self, steps, distro: str) -> None:
        self._steps, self._distro = list(steps), distro
        self._next()

    def stop(self) -> None:
        self._steps = []
        if self._process:
            self._process.kill()
            self._process.waitForFinished(2000)

    def _next(self) -> None:
        if not self._steps:
            self._process = None
            self.finished.emit(True)
            return
        step = self._steps.pop(0)
        self.output.emit(f"— {step.title} —")
        args = environment.step_command(step, self._distro)
        self._process = QProcess(self)
        self._process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._process.readyRead.connect(self._read)
        self._process.finished.connect(self._ended)
        self._process.start(args[0], args[1:])

    def _read(self) -> None:
        text = bytes(self._process.readAll()).decode("utf-8", "replace")
        text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)
        # Progress bars redraw one line with \r. Show only the latest state.
        for line in text.replace("\r\n", "\n").split("\n"):
            if line := line.rstrip("\r").rsplit("\r", 1)[-1].strip():
                self.output.emit(line)

    def _ended(self, code: int) -> None:
        if code == 0:
            self._next()
        else:
            self._process = None
            self.output.emit(f"This step failed (code {code}). The lines above say why.")
            self.finished.emit(False)


class SettingsPage(QWidget):
    theme_chosen = Signal()

    def __init__(self, controller):
        super().__init__()
        self._controller = controller
        settings = controller.settings

        self.model = QComboBox()
        self.model.addItem("Cohere Transcribe 2.0, and WhisperX for languages it doesn't know", models.COHERE)
        self.model.addItem("WhisperX for every language", models.WHISPERX)
        self.model.setCurrentIndex(self.model.findData(settings.model))
        self.model.activated.connect(self._save_environment)
        self.theme = QComboBox()
        self.theme.setIconSize(QSize(24, 16))
        for name, look in LOOKS.items():
            self.theme.addItem(swatch(name), look.title, name)
        self.theme.setCurrentIndex(max(0, self.theme.findData(settings.theme)))
        self.theme.activated.connect(self._save_theme)
        self.theme.setMaximumWidth(200)
        self.logon = QCheckBox("Start when I log on to Windows, in the tray")
        self.logon.toggled.connect(self._set_logon)
        self.scan = QSpinBox(minimum=1, maximum=1440, suffix=" min", value=settings.scan_minutes)
        self.idle = QSpinBox(minimum=1, maximum=1440, suffix=" min", value=settings.idle_minutes)
        for box in (self.scan, self.idle):
            box.setMaximumWidth(130)
            box.editingFinished.connect(self._save_times)
        self.distro = QComboBox()
        self.distro.addItems([DEFAULT_DISTRO, *([settings.distro] if settings.distro else [])])
        self.distro.setCurrentIndex(1 if settings.distro else 0)
        self.distro.activated.connect(self._save_environment)
        self.cohere_env_path, self.env_path = QLineEdit(settings.cohere_env_path), QLineEdit(settings.env_path)
        for box in (self.cohere_env_path, self.env_path):
            box.editingFinished.connect(self._save_environment)
        known = sorted(map(languages.name, languages.COHERE))
        everyday = form(
            ("Speech model", self.model),
            ("", quiet(f"Cohere knows {', '.join(known[:7])},\n{', '.join(known[7:])}.", wrap=False)),
            ("Look for new files every", self.scan), ("Free the graphics card after", self.idle), label_width=180)
        app = form(("Theme", self.theme), ("", self.logon), label_width=180)
        linux = form(("Linux distribution", self.distro), ("Cohere environment", self.cohere_env_path),
                     ("WhisperX environment", self.env_path), label_width=180)

        self._checks = QGridLayout()
        self._checks.setColumnStretch(2, 1)
        self._checks.setHorizontalSpacing(GAP)
        self.setup_button, self._again = primary(QPushButton("Set up")), QPushButton("Check again")
        self.setup_button.clicked.connect(self._set_up)
        self._again.clicked.connect(controller.check_environment)
        buttons = QHBoxLayout()
        buttons.addWidget(self.setup_button)
        buttons.addWidget(self._again)
        buttons.addStretch(1)
        self._output = QPlainTextEdit(readOnly=True, maximumBlockCount=2000)
        self._output.setMinimumHeight(160)
        self._output.hide()

        content = QWidget(objectName="plain")
        content.setMaximumWidth(760)
        inner = QVBoxLayout(content)
        inner.setContentsMargins(0, 0, GAP, 0)
        inner.setSpacing(GAP)
        inner.addWidget(title("Transcribing"))
        inner.addLayout(everyday)
        inner.addSpacing(2 * GAP)
        inner.addWidget(title("App"))
        inner.addLayout(app)
        inner.addSpacing(2 * GAP)
        inner.addWidget(title("Speech models in WSL"))
        inner.addLayout(self._checks)
        inner.addLayout(buttons)
        inner.addSpacing(GAP)
        inner.addLayout(linux)
        inner.addWidget(self._output, 1)
        inner.addStretch(1)
        area = QScrollArea(widgetResizable=True)
        area.setFrameShape(QScrollArea.Shape.NoFrame)
        area.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(area)

        self.setup = Setup(self)
        self.setup.output.connect(self._output.appendPlainText)
        self.setup.finished.connect(self._set_up_done)
        controller.environment_changed.connect(self.show_checks)
        self.show_logon()
        self.show_checks()

    def load_distributions(self) -> None:
        def done(names, error):
            for name in names or []:
                if self.distro.findText(name) < 0:
                    self.distro.addItem(name)
        background.run(wsl.distributions, done)

    def show_logon(self) -> None:
        self.logon.blockSignals(True)
        self.logon.setChecked(autostart.enabled())
        self.logon.blockSignals(False)

    def _set_logon(self, on: bool) -> None:
        autostart.set_enabled(on)
        self._controller.settings.start_at_logon = on
        self._controller.save_settings()

    def _save_theme(self) -> None:
        if self._controller.settings.theme != self.theme.currentData():
            self._controller.settings.theme = self.theme.currentData()
            self._controller.save_settings()
            self.theme_chosen.emit()

    def _save_times(self) -> None:
        settings = self._controller.settings
        if (self.scan.value(), self.idle.value()) != (settings.scan_minutes, settings.idle_minutes):
            settings.scan_minutes, settings.idle_minutes = self.scan.value(), self.idle.value()
            self._controller.save_settings()

    def _save_environment(self) -> None:
        settings = self._controller.settings
        distro = "" if self.distro.currentIndex() == 0 else self.distro.currentText()
        for box, usual in (self.cohere_env_path, Settings.cohere_env_path), (self.env_path, Settings.env_path):
            box.setText(box.text().strip().rstrip("/") or usual)
        wanted = self.model.currentData(), distro, self.cohere_env_path.text(), self.env_path.text()
        if wanted != (settings.model, settings.distro, settings.cohere_env_path, settings.env_path):
            settings.model, settings.distro, settings.cohere_env_path, settings.env_path = wanted
            self._controller.save_settings()

    def show_checks(self) -> None:
        while item := self._checks.takeAt(0):
            item.widget().hide()  # deletion waits for the event loop
            item.widget().deleteLater()
        checks, checking = self._controller.checks, self._controller.status()[0] == "checking"
        if checking and not checks:
            self._checks.addWidget(quiet("Checking…"), 0, 0, 1, 3)
        for row, check in enumerate(checks):
            mark = QLabel("Ready" if check.ok else "Missing")
            mark.setStyleSheet(f"color: {theme().good if check.ok else theme().problem}; font-weight: 700;")
            self._checks.addWidget(mark, row, 0)
            self._checks.addWidget(QLabel(check.title), row, 1)
            self._checks.addWidget(quiet(check.detail), row, 2)
        busy = checking or self.setup.running()
        self._again.setEnabled(not busy)
        self.setup_button.setEnabled(not busy and bool(environment.fix_steps(checks)))

    def _set_up(self) -> None:
        checks = self._controller.checks
        for check in (c for c in checks if c.confirm and not c.ok):
            answer = QMessageBox.question(
                self, "Change the existing environment?",
                f"{check.env} exists, but {check.title} doesn't start from it. Install {check.title} "
                "into it? This can change packages that are already there.\n\n"
                "To leave it alone, choose No and enter a different path for the environment above.")
            if answer != QMessageBox.StandardButton.Yes:
                return
        self._output.clear()
        self._output.show()
        self.setup.start(environment.fix_steps(checks), self._controller.settings.distro)
        self.show_checks()

    def _set_up_done(self, ok: bool) -> None:
        if ok:
            self._output.appendPlainText("Finished. Checking again…")
        self._controller.check_environment()
