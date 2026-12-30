"""Colours, type and the icon. Every theme has the logo's subtitle yellow,
which is kept for words that were transcribed and for a page's one main action.
Windows says whether a theme is light or dark, and its high contrast mode
overrides them all."""

import ctypes
import sys
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QGridLayout, QLabel, QListWidget, QTableView

GAP = 12
YELLOW = "#FFC933"
# Fansubs have been set in Trebuchet for decades, and Windows comes with it.
CAPTION_FONT = "Trebuchet MS"


@dataclass(frozen=True)
class Theme:
    page: str        # behind everything
    surface: str     # lists and fields
    line: str
    text: str
    quiet: str
    hover: str
    chosen: str      # the selected row
    problem: str
    good: str
    screen: str      # the panel with the running file
    on_screen: str
    screen_quiet: str
    screen_line: str
    screen_box: str  # a caption that isn't a subtitle
    on_caption: str
    caption: str = YELLOW


@dataclass(frozen=True)
class Look:
    """What Settings calls a theme."""
    title: str
    light: Theme
    dark: Theme


# The first one is used until another is chosen.
LOOKS = {
    "black": Look("Black", Theme(
        page="#F4F4F4", surface="#FFFFFF", line="#D4D4D4", text="#1A1A1A", quiet="#5C5C5C", hover="#EAEAEA",
        chosen="#E0E0E0", problem="#B3261E", good="#1F7A4D", screen="#1A1A1A", on_screen="#FFFFFF",
        screen_quiet="#B8B8B8", screen_line="#7D7D7D", screen_box="#3A3A3A", on_caption="#1A1A1A"), Theme(
        page="#1B1B1B", surface="#242424", line="#484848", text="#F0F0F0", quiet="#ABABAB", hover="#2E2E2E",
        chosen="#3B3B3B", problem="#FF9C92", good="#6FD3A0", screen="#000000", on_screen="#FFFFFF",
        screen_quiet="#B0B0B0", screen_line="#808080", screen_box="#333333", on_caption="#1A1A1A")),
    "green": Look("Green", Theme(
        page="#F2F6F3", surface="#FFFFFF", line="#CBD8D0", text="#12332B", quiet="#4A665D", hover="#E4EDE7",
        chosen="#D5E4DB", problem="#B3261E", good="#1F7A4D", screen="#12433A", on_screen="#FFFFFF",
        screen_quiet="#A9CCC0", screen_line="#5E9584", screen_box="#1F5A4E", on_caption="#12332B"), Theme(
        page="#0E1F1A", surface="#152B25", line="#34554B", text="#E9F3EE", quiet="#9DBDB1", hover="#1D3830",
        chosen="#274A40", problem="#FF9C92", good="#6FD3A0", screen="#175045", on_screen="#FFFFFF",
        screen_quiet="#B4D6CA", screen_line="#67A393", screen_box="#256A5C", on_caption="#12332B")),
    "red": Look("Red", Theme(
        page="#F9F4F2", surface="#FFFFFF", line="#E2D0CB", text="#3A1512", quiet="#7A544E", hover="#F2E6E2",
        chosen="#EBD8D3", problem="#B3261E", good="#1F7A4D", screen="#6B1A1A", on_screen="#FFFFFF",
        screen_quiet="#E5BDB6", screen_line="#C0736B", screen_box="#852A28", on_caption="#3A1512"), Theme(
        page="#1F0F0E", surface="#2B1716", line="#5C3632", text="#F8ECEA", quiet="#CBA7A1", hover="#3A201E",
        chosen="#4B2A27", problem="#FFB4A8", good="#6FD3A0", screen="#741F1E", on_screen="#FFFFFF",
        screen_quiet="#EBC6C0", screen_line="#C67A72", screen_box="#8E3230", on_caption="#3A1512")),
    "purple": Look("Purple", Theme(
        page="#F5F4FA", surface="#FFFFFF", line="#D5D1E4", text="#221C4B", quiet="#5F5A80", hover="#EAE8F4",
        chosen="#E0DDF0", problem="#B3261E", good="#1F7A4D", screen="#221C4B", on_screen="#FFFFFF",
        screen_quiet="#B9B3DE", screen_line="#7C73BA", screen_box="#39316F", on_caption="#221C4B"), Theme(
        page="#18142E", surface="#211C3F", line="#443D70", text="#EFEDF9", quiet="#ABA5CE", hover="#2C2653",
        chosen="#3A3268", problem="#FF9C92", good="#6FD3A0", screen="#30286A", on_screen="#FFFFFF",
        screen_quiet="#C1BBE6", screen_line="#857BC6", screen_box="#463C8C", on_caption="#221C4B")),
}


def look(name: str) -> Look:
    """An unknown name, from a newer version perhaps, gives the usual one."""
    return LOOKS.get(name) or next(iter(LOOKS.values()))


def _contrast(palette: QPalette) -> Theme:
    """High contrast: only the colours the user picked in Windows."""
    window, text, base = (c.name() for c in (palette.window().color(), palette.windowText().color(),
                                             palette.base().color()))
    chosen, on_chosen = palette.highlight().color().name(), palette.highlightedText().color().name()
    return Theme(page=window, surface=base, line=text, text=text, quiet=text, hover=base, chosen=base,
                 problem=text, good=text, screen=base, on_screen=text, screen_quiet=text, screen_line=text,
                 screen_box=base, caption=chosen, on_caption=on_chosen)


_theme = look("").light


def theme() -> Theme:
    return _theme


class _HighContrast(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint), ("flags", ctypes.c_uint), ("scheme", ctypes.c_void_p)]


def _high_contrast() -> bool:
    if sys.platform != "win32":
        return False
    found = _HighContrast(size=ctypes.sizeof(_HighContrast))
    ctypes.windll.user32.SystemParametersInfoW(0x42, found.size, ctypes.byref(found), 0)  # SPI_GETHIGHCONTRAST
    return bool(found.flags & 1)


def mode() -> str:
    """contrast | dark | light: what Windows is set to."""
    if _high_contrast():
        return "contrast"
    return "dark" if QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark else "light"


def apply(window, name: str) -> None:
    """Colour the whole app, and this window's widgets, in one of the LOOKS."""
    global _theme
    app = QApplication.instance()
    if mode() == "contrast":
        app.setPalette(QPalette())
        _theme = _contrast(app.palette())
    else:
        _theme = look(name).dark if mode() == "dark" else look(name).light
        app.setPalette(_palette(_theme))
    window.setStyleSheet(stylesheet())


def _palette(t: Theme) -> QPalette:
    palette, role = QPalette(), QPalette.ColorRole
    for colour, roles in ((t.page, (role.Window, role.AlternateBase)),
                          (t.surface, (role.Base, role.Button, role.ToolTipBase)),
                          (t.text, (role.WindowText, role.Text, role.ButtonText, role.ToolTipText, role.Link,
                                    role.HighlightedText, role.Accent)),
                          (t.quiet, (role.PlaceholderText,)), (t.chosen, (role.Highlight,)), (t.line, (role.Mid,))):
        for one in roles:
            palette.setColor(one, QColor(colour))
    faded = QColor(t.quiet)
    faded.setAlpha(140)
    for one in (role.WindowText, role.Text, role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, one, faded)
    return palette


def stylesheet() -> str:
    t = _theme
    here = Path(__file__).parent.as_posix()
    arrows = "ink" if QColor(t.surface).lightness() > 127 else "pale"
    edge = t.line if t.screen == t.surface else t.screen  # high contrast
    return f"""
        QWidget#body {{ background: {t.page}; }}
        QScrollArea, QWidget#plain {{ background: transparent; }}
        QLabel[quiet="true"] {{ color: {t.quiet}; }}
        QLabel[title="true"] {{ font-family: "{CAPTION_FONT}"; font-size: 17px; font-weight: 700; }}

        QPushButton {{ background: {t.surface}; color: {t.text}; border: 1px solid {t.line}; border-radius: 6px;
                       padding: 6px 14px; }}
        QPushButton:hover {{ background: {t.hover}; }}
        QPushButton:pressed {{ background: {t.chosen}; }}
        QPushButton:focus {{ border: 2px solid {t.text}; padding: 5px 13px; }}
        QPushButton:disabled {{ color: {t.quiet}; background: transparent; }}
        QPushButton[primary="true"]:enabled {{ background: {t.caption}; color: {t.on_caption};
                                               border-color: {t.caption}; font-weight: 600; }}
        QPushButton[primary="true"]:enabled:focus {{ border-color: {t.text}; }}

        QLineEdit, QComboBox, QSpinBox {{ background: {t.surface}; color: {t.text}; border: 1px solid {t.line};
                                          border-radius: 6px; padding: 6px 9px; min-height: 18px;
                                          selection-background-color: {t.text};
                                          selection-color: {t.surface}; }}
        QLineEdit:hover, QComboBox:hover, QSpinBox:hover {{ border-color: {t.quiet}; }}
        QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border: 2px solid {t.text}; padding: 5px 8px; }}
        QLineEdit:disabled, QComboBox:disabled {{ background: transparent; color: {t.quiet}; }}
        QComboBox::drop-down {{ border: none; width: 28px; }}
        QComboBox::down-arrow {{ image: url("{here}/down-{arrows}.svg"); width: 16px; height: 16px; }}
        QComboBox QAbstractItemView {{ background: {t.surface}; color: {t.text}; border: 1px solid {t.line};
                                       selection-background-color: {t.chosen}; selection-color: {t.text}; }}
        QSpinBox::up-button, QSpinBox::down-button {{ border: none; background: transparent; width: 24px; }}
        QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {t.hover}; }}
        QSpinBox::up-arrow {{ image: url("{here}/up-{arrows}.svg"); width: 12px; height: 12px; }}
        QSpinBox::down-arrow {{ image: url("{here}/down-{arrows}.svg"); width: 12px; height: 12px; }}

        QPushButton#drop {{ background: transparent; border: 2px dashed {t.screen_line}; border-radius: 10px;
                            padding: 0 16px; font-size: 15px; }}
        QPushButton#drop:hover, QPushButton#drop:focus {{ border-color: {t.text}; background: {t.surface}; }}
        QPushButton#drop[over="true"] {{ background: {t.caption}; color: {t.on_caption};
                                         border: 2px solid {t.caption}; font-weight: 600; }}

        QTabBar {{ background: transparent; }}
        QTabBar::tab {{ background: transparent; color: {t.quiet}; border: none;
                        border-bottom: 3px solid transparent; padding: 6px 2px 5px 2px; margin-right: 22px; }}
        QTabBar::tab:hover {{ color: {t.text}; }}
        QTabBar::tab:selected {{ color: {t.text}; font-weight: 600; border-bottom-color: {t.text}; }}
        QTabBar::tab:selected:focus {{ background: {t.chosen}; }}
        QTabBar#nav::tab {{ font-family: "{CAPTION_FONT}"; font-size: 17px; }}

        QFrame#banner {{ background: {t.surface}; border: 1px solid {t.quiet}; border-radius: 8px; }}
        QFrame#banner[problem="true"] {{ border-color: {t.problem}; }}
        QFrame#screen {{ background: {t.screen}; border: 1px solid {edge}; border-radius: 14px; }}
        QFrame#screen QLabel {{ color: {t.screen_quiet}; }}
        QFrame#screen QLabel[title="true"] {{ color: {t.on_screen}; }}
        QFrame#screen QPushButton {{ background: transparent; color: {t.on_screen};
                                     border: 1px solid {t.screen_line}; }}
        QFrame#screen QPushButton:hover {{ background: {t.screen_box}; }}
        QFrame#screen QPushButton:focus {{ border: 2px solid {t.on_screen}; }}
        QFrame#screen QPushButton:disabled {{ color: {t.screen_quiet}; }}

        QTableView, QListWidget, QPlainTextEdit {{ background: {t.surface}; border: 1px solid {t.line};
                                                   border-radius: 8px; padding: 4px; outline: none; }}
        QTableView:focus, QListWidget:focus, QPlainTextEdit:focus {{ border-color: {t.text}; }}
        QTableView::item {{ padding: 0 8px; border: none; }}
        QTableView::item:selected, QListWidget::item:selected {{ background: {t.chosen}; color: {t.text}; }}
        QListWidget::item {{ padding: 3px 8px; border-radius: 5px; }}
        QListWidget::item:hover:!selected {{ background: {t.hover}; }}
        QHeaderView {{ background: transparent; border: none; }}
        QHeaderView::section {{ background: {t.surface}; color: {t.quiet}; border: none;
                                border-bottom: 1px solid {t.line}; padding: 6px 11px; }}
    """


def quiet(text: str = "", wrap: bool = True) -> QLabel:
    """In a form, a label that wraps takes more height than it needs."""
    label = QLabel(text)
    label.setProperty("quiet", True)
    label.setWordWrap(wrap)
    return label


def title(text: str = "") -> QLabel:
    label = QLabel(text)
    label.setProperty("title", True)
    return label


def form(*rows, label_width: int = 0) -> QGridLayout:
    """Labels on the left, each level with its field. (QFormLayout puts them too high.)"""
    grid = QGridLayout()
    grid.setHorizontalSpacing(2 * GAP)
    grid.setVerticalSpacing(GAP)
    grid.setColumnStretch(1, 1)
    grid.setColumnMinimumWidth(0, label_width)
    for row, (text, field) in enumerate(rows):
        if text:
            label = QLabel(text)
            label.setBuddy(field)
            grid.addWidget(label, row, 0)
        narrow = field.maximumWidth() < 1000  # or it would hold the column back
        grid.addWidget(field, row, 1, Qt.AlignmentFlag.AlignLeft if narrow else Qt.AlignmentFlag(0))
    return grid


def primary(button):
    """The one thing to do on a page."""
    button.setProperty("primary", True)
    return button


def flag(widget, name: str, on: bool) -> None:
    """Set a property the stylesheet looks at."""
    if widget.property(name) != on:
        widget.setProperty(name, on)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


def animations_on() -> bool:
    """Windows' Settings > Accessibility > Visual effects > Animation effects."""
    if sys.platform != "win32":
        return True
    on = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)  # SPI_GETCLIENTAREAANIMATION
    return bool(on.value)


class _Hint:
    """A list that says what belongs in it while it is empty."""

    hint = ""

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self.hint and not self.model().rowCount():
            painter = QPainter(self.viewport())
            painter.setPen(QColor(_theme.quiet))
            painter.drawText(QRect(self.viewport().rect()).adjusted(24, 24, -24, -24),
                             int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap), self.hint)

    def set_hint(self, text: str) -> None:
        if text != self.hint:
            self.hint = text
            self.setAccessibleDescription(text)
            self.viewport().update()


class HintTable(_Hint, QTableView):
    pass


class HintList(_Hint, QListWidget):
    pass


def swatch(name: str) -> QIcon:
    """A theme in small: the screen with a caption on it."""
    colours, picture = look(name).light, QPixmap(48, 32)
    picture.fill(Qt.GlobalColor.transparent)
    painter = QPainter(picture)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(colours.screen_line), 2))
    painter.setBrush(QColor(colours.screen))
    painter.drawRoundedRect(1, 1, 46, 30, 6, 6)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(colours.caption))
    painter.drawRoundedRect(8, 17, 26, 8, 3, 3)
    painter.end()
    return QIcon(picture)


def icon() -> QIcon:
    """tools/make_logo.py draws it."""
    return QIcon(str(Path(__file__).with_name("icon.ico")))
