"""Colours, spacing and the icon. Colours come from the system palette, so
the window follows Windows' light and dark modes."""

from pathlib import Path

from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import QApplication, QLabel

GAP = 12
STATUS_COLOURS = {"checking": "#8a8a8a", "problem": "#d13438", "old": "#d08700", "paused": "#d08700",
                  "busy": "#2b88d8", "ready": "#2e9d5b"}


def _mix(a: QColor, b: QColor, share: float) -> str:
    return QColor(*(round(x * (1 - share) + y * share) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3]))).name()


def stylesheet() -> str:
    palette = QApplication.palette()
    window, text, accent = palette.window().color(), palette.windowText().color(), palette.highlight().color()
    base = palette.base().color()
    border, quiet, card = _mix(window, text, .22), _mix(window, text, .66), _mix(base, text, .025)
    return f"""
        QLabel[quiet="true"] {{ color: {quiet}; }}
        QLabel[title="true"] {{ font-size: 15px; font-weight: 600; }}
        QFrame#card {{ background: {card}; border: 1px solid {border}; border-radius: 8px; }}
        QFrame#banner {{ background: {_mix(window, QColor('#d08700'), .16)}; border-radius: 8px; }}
        QPushButton#drop {{ background: {card}; border: 2px dashed {border}; border-radius: 10px;
                            font-size: 17px; font-weight: 600; padding: 28px; }}
        QPushButton#drop:hover, QPushButton#drop:focus {{ border-color: {accent.name()}; }}
        QPushButton#drop[over="true"] {{ border: 2px solid {accent.name()};
                                         background: {_mix(base, accent, .15)}; }}
    """


def quiet(text: str = "", wrap: bool = True) -> QLabel:
    """In a form, a label that wraps takes more height than it needs."""
    label = QLabel(text)
    label.setProperty("quiet", True)
    label.setWordWrap(wrap)
    return label


def title(text: str) -> QLabel:
    label = QLabel(text)
    label.setProperty("title", True)
    return label


def icon() -> QIcon:
    """tools/make_logo.py draws it."""
    return QIcon(str(Path(__file__).with_name("icon.ico")))
