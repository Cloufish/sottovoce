import types

import pytest

from whisperx_transcriber.worker import live as live_module
from whisperx_transcriber.worker.cues import LINE, width
from whisperx_transcriber.worker.live import Live, newest

TEXT = "Als Zarathustra dreißig Jahre alt war, verließ er seine Heimat und den See seiner Heimat und ging in das Gebirge."


def test_the_newest_two_lines():
    assert newest("") == [] and newest("  Als ") == ["Als"]
    assert newest(TEXT) == ["verließ er seine Heimat und den See seiner", "Heimat und ging in das Gebirge."]


@pytest.mark.parametrize("text", [TEXT, "吾輩は猫である。名前はまだ無い。どこで生れたかとんと見当がつかぬ。" * 4, "x" * 200])
def test_lines_fit_and_only_the_last_one_changes(text):
    earlier = []
    for end in range(1, len(text) + 1):
        lines = newest(text[:end])
        assert len(lines) <= 2 and (all(width(line) <= LINE for line in lines) or " " not in text and text[0] == "x")
        if len(lines) == 2 and (not earlier or earlier[-1] != lines[0]):
            earlier.append(lines[0])
    assert len(earlier) == len(set(earlier))  # a finished line never comes back different


def test_half_a_character_is_left_out():
    assert newest("Gr\ufffd") == ["Gr"]


class Tokens(list):
    """As much of a tensor as Live uses."""
    ndim = 1

    def tolist(self):
        return list(self)


@pytest.fixture
def said(monkeypatch):
    clock = iter(range(100, 10_000))
    monkeypatch.setattr(live_module, "time", types.SimpleNamespace(monotonic=lambda: next(clock)))
    return []


def test_it_follows_the_first_piece_that_is_not_finished(said):
    live = Live(lambda tokens: "".join(map(chr, tokens)), [0], lambda *what: said.append(what))
    prompt = Tokens([[1, 2], [1, 2]])
    prompt.ndim = 2
    live.put(prompt)
    for step in ("ax", "by", "\0z", "\0w", "\0\0"):
        live.put(Tokens(map(ord, step)))
    live.end()
    assert said == [(1, 0, "a"), (2, 0, "ab"), (3, 1, "xyz"), (4, 1, "xyzw")] and live.steps == 5


def test_it_does_not_look_at_every_token(said, monkeypatch):
    monkeypatch.setattr(live_module, "EVERY", 10)
    live = Live(lambda tokens: str(len(tokens)), [0], lambda *what: said.append(what))
    prompt = Tokens([[1]])
    prompt.ndim = 2
    live.put(prompt)
    for _ in range(30):
        live.put(Tokens([5]))
    assert len(said) in (2, 3)
