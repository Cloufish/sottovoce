import os
from pathlib import Path

import pytest

from whisperx_transcriber.jobqueue import Job
from whisperx_transcriber.ui import screen as screen_module
from whisperx_transcriber.ui import style
from whisperx_transcriber.ui.main_window import MainWindow
from whisperx_transcriber.ui.screen import EMPTY, Screen, parse
from whisperx_transcriber.worker.srt import to_srt

CUES = [{"start": 192.3, "end": 192.4, "text": "Il partit,\net ne revint pas."}, {"start": 200, "end": 201, "text": "Fin"}]


@pytest.fixture
def screen(qtbot, monkeypatch):
    monkeypatch.setattr(screen_module, "animations_on", lambda: True)
    made = Screen()
    qtbot.addWidget(made)
    made.show()
    return made


def test_it_reads_what_the_app_writes():
    assert parse(to_srt(CUES)) == [(192.3, 192.4, ["Il partit,", "et ne revint pas."]), (200, 201, ["Fin"])]


@pytest.mark.parametrize("text", ["", "de\n", "1\n00:00:01,000 --> 00:00:02,000\n", "1\nnonsense --> x\nHi\n"])
def test_a_file_without_subtitles_gives_none(text):
    assert parse(text) == []


def test_subtitles_play_while_a_file_is_running(screen, qtbot):
    screen.set_running(True)
    screen.play(r"D:\a\Chapitre 03.mp3", parse(to_srt(CUES)))
    assert screen.caption.lines == ["Il partit,", "et ne revint pas."] and screen.caption.words
    assert screen.source.text() == "From Chapitre 03.mp3, at 3:12"
    qtbot.waitUntil(lambda: screen.caption.lines == ["Fin"], timeout=4000)
    assert not screen._timer.isActive()  # the last one stays


def test_nothing_moves_when_idle_hidden_or_without_animations(screen, monkeypatch):
    cues = parse(to_srt(CUES))
    screen.play("a.mp3", cues)
    assert screen.caption.words and not screen._timer.isActive()
    screen.set_running(True)
    screen.bar.setRange(0, 0)
    assert screen._timer.isActive() and screen.bar._timer.isActive()
    screen.hide()
    assert not screen._timer.isActive() and not screen.bar._timer.isActive()
    monkeypatch.setattr(screen_module, "animations_on", lambda: False)
    screen.show()
    assert not screen._timer.isActive() and not screen.bar._timer.isActive()


def test_every_shape_can_be_drawn(screen):
    for lines in (["one"], ["longer first line", "short"], ["short", "a longer second line"], ["same", "same"], ["x" * 500], []):
        screen.caption.show_lines(lines, True)
        screen.grab()
    for value in (0, 1, 50, 100):
        screen.bar.setRange(0, 100)
        screen.bar.setValue(value)
        screen.grab()


def test_the_window_shows_the_latest_subtitles(world, qtbot):
    controller = world.controller()
    window = MainWindow(controller)
    qtbot.addWidget(window)
    shown = window.queue_page.screen
    assert shown.caption.lines == EMPTY and not shown.caption.words
    controller.start()
    path = world.media("a.mp3")
    controller.drop([path], "German")
    qtbot.waitUntil(lambda: len(controller.queue.finished("done")) == 1, timeout=8000)
    job = controller.queue.finished("done")[0]
    assert os.path.normcase(job.subtitles) == os.path.normcase(str(Path(path).with_suffix(".srt")))
    Path(job.subtitles).write_text(to_srt(CUES), encoding="utf-8")
    window.queue_page._played = None
    window.queue_page.refresh()
    qtbot.waitUntil(lambda: shown.caption.words, timeout=3000)
    assert "a.mp3" in shown.source.text()


def test_missing_subtitles_are_no_problem(world, qtbot):
    controller, got = world.controller(), []
    controller.read_subtitles(Job(1, "a.mp3", "", None, "dropped", subtitles=str(world.tmp / "gone.srt")), got.append)
    qtbot.waitUntil(lambda: got == [""], timeout=3000)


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
