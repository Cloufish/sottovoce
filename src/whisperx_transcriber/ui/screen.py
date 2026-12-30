"""The panel at the top of the queue: the file being transcribed, and the
subtitles of the one before it, played like on a film. It is the logo at work:
a caption of two lines, and sound that turns into words."""

import math
import ntpath
import random
import re

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QProgressBar, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from .style import CAPTION_FONT, GAP, animations_on, quiet, theme, title

EMPTY = ["Subtitles show up here", "when a file is done."]
_TIME = re.compile(r"(\d+):(\d\d):(\d\d)[,.](\d{3}) --> (\d+):(\d\d):(\d\d)[,.](\d{3})")


def parse(srt: str) -> list[tuple[float, float, list[str]]]:
    """(start, end, lines) of each subtitle."""
    cues = []
    for block in re.split(r"\n\s*\n", srt.replace("\r\n", "\n")):
        lines = block.strip().split("\n")
        for i, line in enumerate(lines[:2]):
            if match := _TIME.match(line):
                h, m, s, ms, h2, m2, s2, ms2 = map(int, match.groups())
                if text := [t for t in lines[i + 1:] if t.strip()]:
                    cues.append((h * 3600 + m * 60 + s + ms / 1000, h2 * 3600 + m2 * 60 + s2 + ms2 / 1000, text))
                break
    return cues


def _outline(corners: list[tuple[float, float, float]]) -> QPainterPath:
    """A closed shape from (x, y, radius) of each corner."""
    path, count = QPainterPath(), len(corners)
    for i, (x, y, radius) in enumerate(corners):
        here = QPointF(x, y)

        def towards(other):
            line = QPointF(other[0], other[1]) - here
            length = math.hypot(line.x(), line.y()) or 1
            return here + line * (min(radius, length / 2) / length)
        before, after = towards(corners[i - 1]), towards(corners[(i + 1) % count])
        path.lineTo(before) if i else path.moveTo(before)
        path.quadTo(here, after)
    path.closeSubpath()
    return path


class Caption(QWidget):
    """One subtitle, boxed line by line like the logo."""

    SIZE, PAD, CORNER, NOTCH = 23, 16, 11, 5

    def __init__(self):
        super().__init__()
        self.lines, self.words = EMPTY, False
        self._font = QFont(CAPTION_FONT)
        self._font.setPixelSize(self.SIZE)
        self._font.setBold(True)
        self._step = math.ceil(QFontMetricsF(self._font).height() + 9)
        self.setFixedHeight(2 * self._step)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def show_lines(self, lines: list[str], words: bool) -> None:
        """words: these were transcribed, and aren't just a message."""
        self.lines, self.words = lines[:2], words
        self.setAccessibleName(" ".join(self.lines))
        self.update()

    def paintEvent(self, event) -> None:
        if not self.lines:
            return
        painter, t = QPainter(self), theme()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        metrics, step = QFontMetricsF(self._font), self._step
        lines = [metrics.elidedText(line, Qt.TextElideMode.ElideRight, self.width() - 2 * self.PAD)
                 for line in self.lines]
        widths = [metrics.horizontalAdvance(line) + 2 * self.PAD for line in lines]
        if len(widths) == 2 and abs(widths[0] - widths[1]) < 2 * self.CORNER + self.NOTCH:
            widths = [max(widths)] * 2  # too small a step to round
        r, bottom = self.CORNER, step * len(lines)
        top = self.height() - bottom  # subtitles stand on the lower edge
        corners = [(0, top, r), (widths[0], top, r)]
        if len(widths) == 2 and widths[0] != widths[1]:
            inner, outer = (self.NOTCH, r) if widths[0] < widths[1] else (r, self.NOTCH)
            corners += [(widths[0], top + step, inner), (widths[1], top + step, outer)]
        corners += [(widths[-1], top + bottom, r), (0, top + bottom, r)]
        painter.fillPath(_outline(corners), QColor(t.caption if self.words else t.screen_box))
        painter.setFont(self._font)
        painter.setPen(QColor(t.on_caption if self.words else t.on_screen))
        for i, line in enumerate(lines):
            painter.drawText(QRectF(self.PAD, top + i * step, self.width(), step),
                             int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), line)


class SoundBar(QProgressBar):
    """Progress: sound on the right, and on the left the words it became.
    Without a percentage (range 0 to 0) the sound moves. Disabled, it is silence."""

    STEP, THICK = 8, 3

    def __init__(self):
        super().__init__()
        self.setTextVisible(False)
        self.setFixedHeight(30)
        self._phase, self._bars, self._words = 0.0, [], []
        self._timer = QTimer(self, interval=60, timeout=self._move)
        self.set_sound("")

    def set_sound(self, name: str) -> None:
        """Made up from the name, so that each file looks like itself."""
        pick = random.Random(name)
        self._bars, self._words, loud = [], [], .5
        while len(self._bars) < 400:
            length = pick.choice((1, 2, 2, 3, 3, 4, 5))
            self._words.append((len(self._bars), length))
            loud = min(1.0, max(.35, loud + pick.uniform(-.3, .3)))
            self._bars += [loud * pick.uniform(.45, 1) for _ in range(length)] + [.12]
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(300, 30)

    def _measured(self) -> bool:
        return self.maximum() > self.minimum()

    def _move(self) -> None:
        self._phase += .35
        self.update()

    def _keep_moving(self) -> None:
        wanted = self.isEnabled() and self.isVisible() and not self._measured() and animations_on()
        if wanted != self._timer.isActive():
            self._timer.start() if wanted else self._timer.stop()

    def setRange(self, low: int, high: int) -> None:
        super().setRange(low, high)
        self._keep_moving()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.EnabledChange:
            self._keep_moving()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._keep_moving()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._keep_moving()

    def paintEvent(self, event) -> None:
        painter, t = QPainter(self), theme()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        count, middle, thick = self.width() // self.STEP, self.height() / 2, self.THICK
        done = count * self.value() / self.maximum() if self._measured() and self.isEnabled() else 0
        painter.setBrush(QColor(t.on_screen))
        start = 0
        for first, length in self._words:
            if first + length > done:
                break
            start = first + length + 1
            painter.drawRoundedRect(QRectF(first * self.STEP, middle - 2, length * self.STEP - 4, 4), 2, 2)
        painter.setBrush(QColor(t.screen_line))
        for i in range(start, min(count, len(self._bars))):
            loud = self._bars[i] if self.isEnabled() else 0
            if self._timer.isActive():
                loud *= .6 + .4 * math.sin(self._phase + i * .45)
            tall = max(thick, loud * self.height())
            painter.drawRoundedRect(QRectF(i * self.STEP, middle - tall / 2, thick, tall), thick / 2, thick / 2)


class Screen(QFrame):
    cancelled = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("screen")
        self.name, self.detail, self.source = title(), quiet(), quiet(wrap=False)
        self.stage, self.percent = quiet(wrap=False), quiet(wrap=False)
        for label in (self.name, self.detail, self.source, self.stage):
            label.setTextFormat(Qt.TextFormat.PlainText)
        for label in (self.name, self.source):  # a long name must not widen the window
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.cancel = QPushButton("Cancel")
        self.cancel.clicked.connect(self.cancelled)
        self.caption, self.bar = Caption(), SoundBar()
        self._cues, self._at, self._from, self._playing = [], 0, "", False
        self._timer = QTimer(self, singleShot=True, timeout=self._next)

        head = QGridLayout()
        head.setHorizontalSpacing(GAP)
        head.setVerticalSpacing(2)
        head.addWidget(self.name, 0, 0)
        head.addWidget(self.detail, 1, 0)
        head.addWidget(self.cancel, 0, 1, 2, 1, Qt.AlignmentFlag.AlignTop)
        head.setColumnStretch(0, 1)
        foot = QHBoxLayout()
        foot.addWidget(self.stage, 1)
        foot.addWidget(self.percent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 16)
        layout.setSpacing(0)
        layout.addLayout(head)
        layout.addSpacing(18)
        layout.addWidget(self.caption)
        layout.addSpacing(6)
        layout.addWidget(self.source)
        layout.addSpacing(16)
        layout.addWidget(self.bar)
        layout.addSpacing(4)
        layout.addLayout(foot)
        policy = self.cancel.sizePolicy()
        policy.setRetainSizeWhenHidden(True)  # the panel keeps its height
        self.cancel.setSizePolicy(policy)

    def set_running(self, running: bool) -> None:
        self.cancel.setVisible(running)
        self.bar.setEnabled(running)
        if running != self._playing:
            self._playing = running
            self._keep_playing()
        if not running:
            self.stage.setText("")
            self.percent.setText("")

    def play(self, path: str, cues) -> None:
        """Show a finished file's subtitles, each as long as in the film."""
        self._cues, self._at, self._from = cues, 0, ntpath.basename(path)
        self._show_cue()
        self._keep_playing()

    def _show_cue(self) -> None:
        if not self._cues:
            self.caption.show_lines(EMPTY, False)
            self.source.setText("")
            return
        start, _, lines = self._cues[self._at]
        self.caption.show_lines(lines, True)
        minutes, seconds = divmod(int(start), 60)
        self.source.setText(f"From {self._from}, at {minutes}:{seconds:02}")

    def _keep_playing(self) -> None:
        more = self._at + 1 < len(self._cues)
        if not (more and self._playing and self.isVisible() and animations_on()):
            self._timer.stop()
        elif not self._timer.isActive():
            start, end, _ = self._cues[self._at]
            self._timer.start(int(1000 * min(6.0, max(1.5, end - start))))

    def _next(self) -> None:
        self._at += 1
        self._show_cue()
        self._keep_playing()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._keep_playing()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._timer.stop()
