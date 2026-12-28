"""Editing profiles: a name, a language and folders. Changes save at once."""

import ntpath

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLineEdit, QListWidget,
                               QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout, QWidget)

from .. import languages, models
from ..profiles import Profile, owner_of_folder
from .style import GAP, quiet


class ProfilesPage(QWidget):
    changed = Signal()

    def __init__(self, controller):
        super().__init__()
        self._controller = controller
        self.list = QListWidget()
        self.list.setAccessibleName("Profiles")
        self.list.currentRowChanged.connect(self._show)
        self.name = QLineEdit()
        self.name.editingFinished.connect(self._rename)
        self.language = QComboBox()
        self.language.addItem("Auto-detect", None)
        for code, name in sorted(languages.NAMES.items(), key=lambda item: item[1]):
            exact = code in languages.ALIGNED | languages.COHERE
            self.language.addItem(name if exact else f"{name} (less exact timing)", code)
        self.language.activated.connect(self._set_language)
        self.used = quiet(wrap=False)
        self.folders = QListWidget()
        self.folders.setAccessibleName("Watched folders")
        self.folders.currentRowChanged.connect(lambda row: self._remove_folder.setEnabled(row >= 0))

        add, self._remove = QPushButton("New profile"), QPushButton("Delete")
        add.clicked.connect(self.add_profile)
        self._remove.clicked.connect(self._delete)
        left = QVBoxLayout()
        left.addWidget(self.list, 1)
        buttons = QHBoxLayout()
        buttons.addWidget(add)
        buttons.addWidget(self._remove)
        left.addLayout(buttons)

        add_folder, self._remove_folder = QPushButton("Add folder…"), QPushButton("Remove folder")
        add_folder.clicked.connect(self._choose_folder)
        self._remove_folder.clicked.connect(self._drop_folder)
        self._remove_folder.setEnabled(False)
        folder_buttons = QHBoxLayout()
        folder_buttons.addWidget(add_folder)
        folder_buttons.addWidget(self._remove_folder)
        folder_buttons.addStretch(1)
        self._form = QWidget()
        right = QVBoxLayout(self._form)
        right.setContentsMargins(GAP, 0, 0, 0)
        form = QFormLayout()
        form.setSpacing(GAP)
        form.addRow("&Name", self.name)
        form.addRow("&Language", self.language)
        form.addRow("", self.used)
        right.addLayout(form)
        right.addSpacing(GAP)
        right.addWidget(quiet("Watched folders. New files here and in subfolders are transcribed in this "
                              "language. If another profile has a folder inside one of these, that folder "
                              "follows the other profile."))
        right.addWidget(self.folders, 1)
        right.addLayout(folder_buttons)

        layout = QHBoxLayout(self)
        layout.addLayout(left, 1)
        layout.addWidget(self._form, 3)
        controller.scanned.connect(self._show_folders)
        controller.environment_changed.connect(self._show_model)
        self.reload()

    @property
    def _profiles(self) -> list[Profile]:
        return self._controller.settings.profiles

    def _current(self) -> Profile | None:
        row = self.list.currentRow()
        return self._profiles[row] if 0 <= row < len(self._profiles) else None

    def reload(self, row: int = 0) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        self.list.addItems([p.name for p in self._profiles])
        self.list.setCurrentRow(min(row, len(self._profiles) - 1))
        self.list.blockSignals(False)
        self._show()

    def _show(self) -> None:
        profile = self._current()
        self._form.setEnabled(profile is not None)
        self._remove.setEnabled(profile is not None)
        self.name.setText(profile.name if profile else "")
        self.language.setCurrentIndex(max(0, self.language.findData(profile.language)) if profile else 0)
        self._show_model()
        self._show_folders()

    def _show_model(self) -> None:
        profile, preferred = self._current(), self._controller.settings.model
        if profile is None:
            self.used.setText("")
            return
        model = models.model_for(profile.language, preferred)
        text = f"Transcribed with {models.TITLES[model]}."
        if profile.language is None and model == models.COHERE:
            text += " It recognises only the languages listed in Settings."
        elif model != preferred:
            text += " Cohere doesn't know this language."
        self.used.setText(text)

    def _show_folders(self) -> None:
        row, profile = self.folders.currentRow(), self._current()
        self.folders.clear()
        for folder in profile.folders if profile else []:
            missing = folder in self._controller.unavailable
            item = QListWidgetItem(folder + (" (not available right now)" if missing else ""))
            if missing:
                item.setForeground(self.palette().placeholderText())
            self.folders.addItem(item)
        self.folders.setCurrentRow(min(row, self.folders.count() - 1))

    def _save(self) -> None:
        self._controller.save_settings()
        self.changed.emit()

    def warn(self, text: str) -> None:
        QMessageBox.warning(self, "Profiles", text)

    def _free_name(self, wanted: str) -> str:
        taken, name, number = {p.name.lower() for p in self._profiles}, wanted, 2
        while name.lower() in taken:
            name, number = f"{wanted} {number}", number + 1
        return name

    def add_profile(self) -> None:
        self._profiles.append(Profile(self._free_name("New profile")))
        self.reload(len(self._profiles) - 1)
        self._save()
        self.name.setFocus()
        self.name.selectAll()

    def _delete(self) -> None:
        profile = self._current()
        answer = QMessageBox.question(self, "Delete profile", f"Delete the profile “{profile.name}”? Its folders "
                                      "are no longer watched. The files in them are not touched.")
        if answer == QMessageBox.StandardButton.Yes:
            row = self.list.currentRow()
            self._profiles.remove(profile)
            self.reload(row)
            self._save()

    def _rename(self) -> None:
        profile, wanted = self._current(), self.name.text().strip()
        if profile is None or wanted == profile.name:
            return
        if not wanted or any(p is not profile and p.name.lower() == wanted.lower() for p in self._profiles):
            self.name.setText(profile.name)
            self.warn(f"There is already a profile called “{wanted}”." if wanted else "A profile needs a name.")
            return
        settings = self._controller.settings
        if settings.drop_profile == profile.name:
            settings.drop_profile = wanted
        profile.name = wanted
        self.list.currentItem().setText(wanted)
        self._save()

    def _set_language(self) -> None:
        if profile := self._current():
            profile.language = self.language.currentData()
            self._show_model()
            self._save()

    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose a folder to watch")
        if folder:
            self.add_folder_path(folder)

    def add_folder_path(self, folder: str) -> None:
        folder, profile = ntpath.normpath(folder), self._current()
        owner = owner_of_folder(folder, self._profiles)
        if owner:
            self.warn(f"{folder} already belongs to the profile “{owner.name}”.")
            return
        profile.folders.append(folder)
        self._show_folders()
        self._save()

    def _drop_folder(self) -> None:
        row = self.folders.currentRow()
        if row >= 0:
            del self._current().folders[row]
            self._show_folders()
            self._save()
