import pytest

from whisperx_transcriber.ui import screen as screen_module
from whisperx_transcriber.ui import style
from whisperx_transcriber.ui.main_window import MainWindow
from whisperx_transcriber.ui.screen import EMPTY, Screen

@pytest.fixture
def screen(qtbot, monkeypatch):
    monkeypatch.setattr(screen_module, "animations_on", lambda: True)
    made = Screen()
    qtbot.addWidget(made)
    made.show()
    return made


def test_it_shows_the_words_and_when_they_are_spoken(screen):
    screen.set_running(True)
    screen.begin("Chapitre 03.mp3")
    assert screen.caption.lines == EMPTY and not screen.caption.words and screen.source.text() == ""
    screen.say(["Il partit,", "et ne"], 192.3)
    assert screen.caption.lines == ["Il partit,", "et ne"] and screen.caption.words
    assert screen.source.text() == "At 3:12"
    screen.say(["et ne revint pas."], None)  # WhisperX doesn't say when
    assert screen.caption.lines == ["et ne revint pas."] and screen.source.text() == ""


def test_the_last_words_stay_and_say_where_they_are_from(screen):
    screen.set_running(True)
    screen.begin("one.mp3")
    screen.say(["Fin"], 9)
    screen.begin("two.mp3")
    assert screen.caption.lines == ["Fin"] and screen.source.text() == "From one.mp3"
    screen.say(["Fin"], 0)
    assert screen.source.text() == "At 0:00"
    screen.set_running(False)
    assert screen.source.text() == "From two.mp3"


def test_the_words_are_live_even_without_animations(screen, monkeypatch):
    monkeypatch.setattr(screen_module, "animations_on", lambda: False)
    screen.begin("a.mp3")
    for at, words in enumerate(("Der", "Der Zauberer", "Der Zauberer.")):
        screen.say([words], at)
        assert screen.caption.lines == [words] and screen.source.text() == f"At 0:0{at}"


def test_the_sound_moves_only_while_it_can_be_seen(screen, monkeypatch):
    screen.set_running(True)
    screen.bar.setRange(0, 0)
    assert screen.bar._timer.isActive()
    screen.hide()
    assert not screen.bar._timer.isActive()
    monkeypatch.setattr(screen_module, "animations_on", lambda: False)
    screen.show()
    assert not screen.bar._timer.isActive()


def test_every_shape_can_be_drawn(screen):
    for lines in (["one"], ["longer first line", "short"], ["short", "a longer second line"], ["same", "same"], ["x" * 500], []):
        screen.caption.show_lines(lines, True)
        screen.grab()
    for value in (0, 1, 50, 100):
        screen.bar.setRange(0, 100)
        screen.bar.setValue(value)
        screen.grab()


def test_the_window_shows_what_the_worker_writes(world, qtbot):
    controller = world.controller()
    window = MainWindow(controller)
    qtbot.addWidget(window)
    shown = window.queue_page.screen
    controller.start()
    seen = []
    controller.progressed.connect(lambda: seen.append((shown.stage.text(), shown.source.text())))
    controller.drop([world.media("a.mp3")], "German")
    qtbot.waitUntil(lambda: len(controller.queue.finished("done")) == 1, timeout=8000)
    assert ("Transcribing", "At 1:05") in seen and any(stage == "Reading the file…" for stage, _ in seen)
    assert shown.caption.lines == ["Es war einmal", "a.mp3"] and shown.caption.words
    assert shown.source.text() == "From a.mp3"


def test_what_the_screen_says_when_nothing_runs(world, qtbot):
    controller = world.controller()
    window = MainWindow(controller)
    qtbot.addWidget(window)
    controller._checked, controller.checks = True, world.checks
    page, said = window.queue_page, window.queue_page.screen
    page.refresh()
    assert "watched folders start" in said.detail.text()
    world.settings.profiles[0].folders.clear()
    page.refresh()
    assert "add a folder" in said.detail.text()
    controller.pause.pause()
    controller.queue.add_dropped("a.mp3", "German", "de")
    page.refresh()
    assert (said.name.text(), said.detail.text()) == ("Paused", "1 file is waiting.")
    assert not said.cancel.isVisibleTo(said)


def test_pages_and_tabs_stay_together(world, qtbot):
    window = MainWindow(world.controller())
    qtbot.addWidget(window)
    window.nav.setCurrentIndex(1)
    assert window.pages.currentWidget() is window.profiles_page
    window.pages.setCurrentWidget(window.settings_page)
    assert window.nav.tabText(window.nav.currentIndex()) == "Settings"


def test_the_window_follows_windows(world, qtbot, monkeypatch):
    from whisperx_transcriber.ui import main_window
    window = MainWindow(world.controller())
    qtbot.addWidget(window)
    for name, page in (("dark", style.LOOKS["black"].dark.page), ("light", style.LOOKS["black"].light.page)):
        for module in (style, main_window):
            monkeypatch.setattr(module, "mode", lambda name=name: name)
        window._mode = "something else"
        from PySide6.QtCore import QEvent
        window.changeEvent(QEvent(QEvent.Type.ThemeChange))
        qtbot.waitUntil(lambda: style.theme().page == page, timeout=2000)
        assert page in window.styleSheet()
