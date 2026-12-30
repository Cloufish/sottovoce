import json

import pytest
from PySide6.QtGui import QColor, QFont

from whisperx_transcriber import settings as settings_module
from whisperx_transcriber.settings import Settings
from whisperx_transcriber.ui import style
from whisperx_transcriber.ui.main_window import MainWindow

EVERY = [pytest.param(version, id=f"{name}-{kind}") for name, look in style.LOOKS.items()
         for kind, version in (("light", look.light), ("dark", look.dark))]


def contrast(one: str, other: str) -> float:
    """As WCAG defines it: 1 is no difference, 21 is black on white."""
    def light(colour):
        parts = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in QColor(colour).getRgbF()[:3]]
        return .2126 * parts[0] + .7152 * parts[1] + .0722 * parts[2]
    low, high = sorted((light(one), light(other)))
    return (high + .05) / (low + .05)


@pytest.mark.parametrize("t", EVERY)
def test_every_theme_is_readable(t):
    for text, behind in ((t.text, (t.page, t.surface, t.hover, t.chosen)), (t.quiet, (t.page, t.surface, t.chosen)),
                         (t.problem, (t.page, t.surface)), (t.good, (t.page,)), (t.on_screen, (t.screen, t.screen_box)),
                         (t.screen_quiet, (t.screen,)), (t.on_caption, (t.caption,))):
        for colour in behind:
            assert contrast(text, colour) >= 4.5, (text, colour)
    for shape, colour in ((t.screen_line, t.screen), (t.screen_line, t.page), (t.caption, t.screen)):
        assert contrast(shape, colour) >= 3, (shape, colour)


@pytest.fixture
def window(world, qtbot, monkeypatch):
    monkeypatch.setattr(style, "mode", lambda: "light")

    def make():
        made = MainWindow(world.controller())
        qtbot.addWidget(made)
        return made
    return make


def test_black_is_what_new_and_older_settings_get(tmp_path, window):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"scan_minutes": 3}), encoding="utf-8")
    assert Settings().theme == settings_module.load(path)[0].theme == "black" == next(iter(style.LOOKS))
    assert window().settings_page.theme.currentText() == "Black" and style.theme() is style.LOOKS["black"].light


def test_choosing_a_theme(world, window):
    first = window()
    box = first.settings_page.theme
    assert [box.itemText(i) for i in range(box.count())] == ["Black", "Green", "Red", "Purple"]
    box.setCurrentIndex(box.findData("green")), box.activated.emit(1)
    assert style.theme() is style.LOOKS["green"].light and style.theme().page in first.styleSheet()
    saved, _ = settings_module.load(world.tmp / "config" / "settings.json")
    assert saved.theme == "green"
    world.settings.theme = "purple"
    assert window().settings_page.theme.currentText() == "Purple" and style.theme() is style.LOOKS["purple"].light


def test_only_the_colours_change(window, qapp):
    """A font set here would reach open windows only at the next switch, and make them jump."""
    usual = qapp.font()
    qapp.setFont(QFont("Arial", 13))
    try:
        made = window()
        box = made.settings_page.theme
        box.setCurrentIndex(2), box.activated.emit(2)
        assert (qapp.font().family(), qapp.font().pointSize()) == ("Arial", 13)
    finally:
        qapp.setFont(usual)


def test_a_theme_from_a_newer_version_shows_black(world, window):
    world.settings.theme = "tartan"
    assert window().settings_page.theme.currentText() == "Black" and style.theme() is style.LOOKS["black"].light


def test_high_contrast_overrides_the_theme(world, window, monkeypatch):
    monkeypatch.setattr(style, "mode", lambda: "contrast")
    world.settings.theme = "red"
    window()
    assert style.theme().screen != style.LOOKS["red"].light.screen
