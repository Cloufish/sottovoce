"""Draws the logo: docs/images/logo.svg, and the app's icon.ico.

    uv run python tools/make_logo.py

The logo is a caption of two lines. The first is still sound, the second is
already words. Small sizes have drawings of their own, with fewer and thicker
bars on whole pixels, because the large one blurs there.
"""

import struct
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parent.parent
YELLOW, INK = "#FFC933", "#221C4B"


@dataclass
class Drawing:
    grid: int       # the width and height all other numbers refer to
    box: tuple      # top, end of the first line, bottom, and where the second line stops
    corner: float
    notch: float    # the inner corner between the two lines
    bars: tuple     # left, middle, width, gap
    heights: tuple
    words: tuple    # top, height
    spans: tuple    # left and width of each word


LARGE = Drawing(64, (2, 40, 62, 46), 12, 4, (9.5, 21.5, 6.6, 3), (11, 25, 16, 21, 8), (46, 6.6), ((9.5, 15), (28.5, 8.5)))
SMALL = {
    16: Drawing(16, (1, 10, 15, 11), 3, 1, (3, 5.5, 2, 2), (3, 7, 5), (11, 2), ((3, 5),)),
    20: Drawing(20, (1, 13, 19, 14), 4, 1, (3, 7, 2, 2), (4, 8, 6, 4), (14, 2), ((3, 4), (8, 3))),
    24: Drawing(24, (1, 15, 23, 17), 5, 1.5, (3, 8, 2, 2), (4, 10, 6, 8, 4), (17, 2), ((3, 6), (10, 4))),
    32: Drawing(32, (1, 20, 31, 23), 6, 2, (5, 10.5, 3, 2), (5, 13, 7, 11, 5), (23, 3), ((5, 7), (14, 4))),
}
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def svg(d: Drawing) -> str:
    top, middle, bottom, stop = d.box
    right, r, n = d.grid, d.corner, d.notch
    x, centre, width, gap = d.bars
    outline = (f"M{r} {top}H{right - r}A{r} {r} 0 0 1 {right} {top + r}V{middle - r}A{r} {r} 0 0 1 {right - r} {middle}"
               f"H{stop + n}A{n} {n} 0 0 0 {stop} {middle + n}V{bottom - r}A{r} {r} 0 0 1 {stop - r} {bottom}"
               f"H{r}A{r} {r} 0 0 1 0 {bottom - r}V{top + r}A{r} {r} 0 0 1 {r} {top}Z")
    marks = [(x + i * (width + gap), centre - h / 2, width, h) for i, h in enumerate(d.heights)]
    marks += [(left, d.words[0], span, d.words[1]) for left, span in d.spans]
    rects = "\n".join(f'    <rect x="{a:g}" y="{b:g}" width="{w:g}" height="{h:g}" rx="{min(w, h) / 2:g}"/>'
                      for a, b, w, h in marks)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {right} {right}">\n'
            f'  <title>WhisperX Transcriber</title>\n  <path fill="{YELLOW}" d="{outline}"/>\n'
            f'  <g fill="{INK}">\n{rects}\n  </g>\n</svg>\n')


def png(size: int) -> bytes:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QByteArray(svg(SMALL.get(size, LARGE)).encode())).render(painter)
    painter.end()
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(data)


def ico(images: dict[int, bytes]) -> bytes:
    head, body = struct.pack("<HHH", 0, 1, len(images)), b""
    start = 6 + 16 * len(images)
    for size, data in images.items():
        head += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), start + len(body))
        body += data
    return head + body


if __name__ == "__main__":
    (ROOT / "docs/images").mkdir(parents=True, exist_ok=True)
    (ROOT / "docs/images/logo.svg").write_text(svg(LARGE), encoding="utf-8", newline="\n")
    (ROOT / "src/whisperx_transcriber/ui/icon.ico").write_bytes(ico({size: png(size) for size in SIZES}))
