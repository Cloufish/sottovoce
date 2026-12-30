"""What a model is writing, while it writes: the newest two lines, with new
words at the end of the lower one, like live subtitles on television."""

import time

from .cues import LINE, _tokens, width

EVERY = .12  # seconds between two looks at the text


def newest(text: str) -> list[str]:
    """The last two lines. More text never changes the lines before them."""
    text = text.replace("\ufffd", "").strip()  # half of a character
    lines = []
    for start, end in _tokens(text):
        part = (" " if start and text[start - 1].isspace() else "") + text[start:end]
        if lines and width(lines[-1] + part) <= LINE:
            lines[-1] += part
        else:
            lines.append(part.strip())
    return lines[-2:]


class Live:
    """Follows a batch of pieces while it is written. transformers takes this
    as a streamer, and hands put() the next token of every piece at once.

    say(steps, row, text) gets the text of the first piece that isn't finished.
    """

    def __init__(self, decode, ends, say):
        self._decode, self._ends, self._say = decode, set(ends), say
        self._rows: list[list[int]] = []
        self._open: list[bool] = []
        self._last = 0.0
        self.steps = 0

    def put(self, tokens) -> None:
        if tokens.ndim > 1:  # the prompt comes first
            self._rows, self._open = [[] for _ in tokens], [True] * len(tokens)
            return
        self.steps += 1
        for row, token in enumerate(tokens.tolist()):
            if token in self._ends:
                self._open[row] = False
            elif self._open[row]:
                self._rows[row].append(token)
        now = time.monotonic()
        if now - self._last >= EVERY and True in self._open:
            self._last, row = now, self._open.index(True)
            self._say(self.steps, row, self._decode(self._rows[row]))

    def end(self) -> None:
        pass
