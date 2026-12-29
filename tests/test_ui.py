import os
from pathlib import Path

import pytest
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent

from whisperx_transcriber import autostart
from whisperx_transcriber.environment import Check
from whisperx_transcriber.legacy import Legacy
from whisperx_transcriber.profiles import Profile
from whisperx_transcriber.ui import main_window as main_window_module
from whisperx_transcriber.ui.main_window import MainWindow
from whisperx_transcriber.ui.queue_page import replace_question
from whisperx_transcriber.ui.style import icon


@pytest.fixture(autouse=True)
def registry(monkeypatch):
    """Never touch the real logon setting."""
    state = {"on": False}
    monkeypatch.setattr(autostart, "enabled", lambda: state["on"])
    monkeypatch.setattr(autostart, "set_enabled", lambda on: state.update(on=on))
    return state


@pytest.fixture
def open_window(world, qtbot):
    def make(start=True):
        controller = world.controller()
        window = MainWindow(controller)
        qtbot.addWidget(window)
        window.ask_switch = lambda: False
        if start:
            controller.start()
        return window, controller
    return make


def drop(page, *items):
    mime = QMimeData()
    mime.setUrls([QUrl(i) if "://" in i else QUrl.fromLocalFile(i) for i in items])
    page.dropEvent(QDropEvent(QPointF(5, 5), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton,
                              Qt.KeyboardModifier.NoModifier))


def names(jobs):
    return sorted(os.path.basename(j.path) for j in jobs)


def test_the_window_and_tray_say_sottovoce(world, open_window):
    window, _ = open_window(start=False)
    assert window.windowTitle() == "Sottovoce" and window.tray.toolTip().startswith("Sottovoce: ")


def test_dropping_files(world, open_window, qtbot):
    window, c = open_window()
    page = window.queue_page
    assert page.profile_box.currentText() == "German"
    outside, inside = world.media("Żółć #1 100%.mp3"), world.media("w.mp3", world.watched, age=1)
    drop(page, outside, inside, world.media("notes.txt"), "https://example.com/a.mp3")
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 2, timeout=8000)
    assert Path(outside).with_suffix(".srt").read_text() == "de\n"
    assert Path(inside).with_suffix(".srt").read_text() == "fr\n"
    assert "notes.txt" in page.notice.text() and "example.com" in page.notice.toolTip()


def test_existing_subtitles_are_asked_about(world, open_window, qtbot):
    window, c = open_window()
    page, path = window.queue_page, world.media("a.mp3")
    Path(path).with_suffix(".srt").write_text("mine")
    asked = []
    page.ask_replace = lambda paths: asked.append(paths) or False
    drop(page, path)
    qtbot.waitUntil(lambda: asked == [[path]], timeout=3000)
    qtbot.wait(100)
    assert c.queue.waiting() == [] and c.queue.running is None
    page.ask_replace = lambda paths: True
    drop(page, path)
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 1, timeout=8000)
    assert Path(path).with_suffix(".srt").read_text() == "de\n"


def test_skip_is_the_default_answer(qapp):
    box, replace = replace_question(None, [r"C:\a.mp3"])
    assert box.defaultButton() is not replace and box.escapeButton() is not replace
    assert "Skip" in box.defaultButton().text()


def test_list_shows_results_and_actions(world, open_window, qtbot):
    window, c = open_window()
    page = window.queue_page
    drop(page, world.media("a.mp3"), world.media("b fail.mp3"))
    qtbot.waitUntil(lambda: len(c.queue.finished("failed")) == 1, timeout=8000)
    assert [page.tabs.tabText(i) for i in range(3)] == ["Waiting (0)", "Done (1)", "Failed (1)"]
    page.tabs.setCurrentIndex(2)
    row = [page.model.index(0, i).data() for i in range(page.model.columnCount())]
    assert row[0] == "b fail.mp3" and "Invalid data found" in row and row[-1] == "Retry"


def test_a_folder_belongs_to_one_profile(world, open_window, monkeypatch):
    window, c = open_window(start=False)
    page = window.profiles_page
    page.list.setCurrentRow(1)
    warnings = []
    page.warn = warnings.append
    page.add_folder_path(str(world.watched).replace("\\", "/").upper())
    assert world.settings.profiles[1].folders == [] and "French" in warnings[0]
    page.add_folder_path(str(world.elsewhere).replace("\\", "/"))
    assert world.settings.profiles[1].folders == [str(world.elsewhere)]
    assert (world.tmp / "config" / "settings.json").exists()


def test_editing_profiles(world, open_window):
    window, c = open_window(start=False)
    page = window.profiles_page
    page.warn = lambda text: None
    page.add_profile()
    new = world.settings.profiles[-1]
    assert new.name and page.list.currentRow() == 2
    page.name.setText("French"), page.name.editingFinished.emit()
    assert new.name != "French" and page.name.text() == new.name
    page.name.setText("Italiano"), page.name.editingFinished.emit()
    page.language.setCurrentIndex(page.language.findData("it")), page.language.activated.emit(0)
    assert (new.name, new.language) == ("Italiano", "it")
    boxes = window.queue_page.profile_box
    assert [boxes.itemText(i) for i in range(boxes.count())] == ["French", "German", "Italiano"]


def test_closing_keeps_the_app_running(world, open_window):
    window, c = open_window(start=False)
    window.show()
    window.close()
    assert not window.isVisible() and not c._closed


def test_problem_is_shown_with_a_way_to_fix_it(world, open_window, qtbot):
    world.checks = [Check("ffmpeg", "ffmpeg", False, fix=True)]
    window, c = open_window()
    qtbot.waitUntil(lambda: window.banner.isVisibleTo(window), timeout=5000)
    window.banner_button.click()
    assert window.pages.currentWidget() is window.settings_page
    assert window.settings_page.setup_button.isEnabled()


def test_switching_over(world, open_window, qtbot, monkeypatch, registry):
    world.old = Legacy("task", "Ubuntu", "/x", active=True)
    world.settings.profiles.clear()
    imported = [Profile("Polish", "pl", [str(world.watched)])]
    monkeypatch.setattr(main_window_module.legacy, "read_profiles", lambda old: (imported, []))

    def switch_off(old):
        world.old = Legacy("task", "Ubuntu", "/x", active=False)
    monkeypatch.setattr(main_window_module.legacy, "switch_off", switch_off)
    path = world.media("w.mp3", world.watched)
    window, c = open_window(start=False)
    window.ask_switch = lambda: True
    c.start()
    qtbot.waitUntil(lambda: len(c.queue.finished("done")) == 1, timeout=8000)
    assert Path(path).with_suffix(".srt").read_text() == "pl\n"
    assert world.settings.profiles == imported and world.settings.start_at_logon and registry["on"]


def test_failed_import_leaves_the_old_watcher_alone(world, open_window, qtbot, monkeypatch, registry):
    world.old = Legacy("task", "Ubuntu", "/x", active=True)

    def broken(old):
        raise OSError("script is gone")
    monkeypatch.setattr(main_window_module.legacy, "read_profiles", broken)
    monkeypatch.setattr(main_window_module.legacy, "switch_off", lambda old: pytest.fail("must not switch off"))
    window, c = open_window(start=False)
    shown = []
    window.ask_switch, window.warn = lambda: True, shown.append
    c.start()
    qtbot.waitUntil(lambda: bool(shown), timeout=5000)
    assert "script is gone" in shown[0] and not registry["on"] and len(world.settings.profiles) == 2


def test_declining_is_remembered(world, open_window, qtbot):
    world.old = Legacy("task", "Ubuntu", "/x", active=True)
    window, c = open_window(start=False)
    asked = []
    window.ask_switch = lambda: asked.append(1) or False
    c.start()
    qtbot.waitUntil(lambda: world.settings.legacy_declined, timeout=5000)
    c.check_environment()
    qtbot.wait(300)
    assert len(asked) == 1 and window.banner.isVisibleTo(window)


def test_choosing_the_speech_model(world, open_window, qtbot):
    window, c = open_window()
    page, profiles = window.settings_page, window.profiles_page
    qtbot.waitUntil(lambda: c.status()[0] == "ready", timeout=5000)
    assert "Cohere Transcribe" in profiles.used.text()
    page.model.setCurrentIndex(1), page.model.activated.emit(1)
    assert world.settings.model == "whisperx" and "WhisperX" in profiles.used.text()
    qtbot.waitUntil(lambda: len(world.checked) == 2, timeout=5000)
    assert list(world.checked[1]) == ["whisperx"]


def test_a_profile_says_which_model_it_gets(world, open_window):
    window, c = open_window(start=False)
    page = window.profiles_page
    page.language.setCurrentIndex(page.language.findData("cs")), page.language.activated.emit(0)
    assert "WhisperX" in page.used.text()
    page.language.setCurrentIndex(page.language.findData(None)), page.language.activated.emit(0)
    assert "Cohere" in page.used.text() and "recognises only" in page.used.text()


def test_an_empty_environment_path_goes_back_to_the_usual_one(world, open_window):
    window, c = open_window(start=False)
    page = window.settings_page
    page.cohere_env_path.setText("~/mine/"), page.cohere_env_path.editingFinished.emit()
    assert world.settings.cohere_env_path == "~/mine"
    page.cohere_env_path.setText(" "), page.cohere_env_path.editingFinished.emit()
    assert world.settings.cohere_env_path == page.cohere_env_path.text() == "~/cohere-transcribe"


def test_the_icon_has_a_drawing_for_every_size_windows_uses(qapp):
    sizes = {size.width() for size in icon().availableSizes()}
    assert {16, 20, 24, 32, 40, 48, 64, 256} <= sizes
    assert icon().pixmap(256, 256).toImage().pixelColor(20, 128).name() == "#ffc933"
