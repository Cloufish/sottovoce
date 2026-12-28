import pytest

from whisperx_transcriber.worker.pieces import FRAME, MOST, cut


def sound(*parts):
    """Speech likelihood and loudness from (seconds, likelihood) parts."""
    speech = [p for seconds, p in parts for _ in range(round(seconds / FRAME))]
    return speech, [p * p for p in speech]


def near(pieces, expected):
    assert len(pieces) == len(expected), pieces
    for piece, wanted in zip(pieces, expected):
        assert piece == pytest.approx(wanted, abs=0.05)


def test_long_silences_are_left_out():
    near(cut(*sound((5, 0), (10, 0.9), (20, 0), (8, 0.9), (5, 0))), [(4.75, 15.25), (34.75, 43.25)])


def test_a_short_pause_does_not_cut():
    near(cut(*sound((10, 0.9), (0.8, 0), (10, 0.9))), [(0, 20.8)])


def test_quiet_speech_is_kept():
    near(cut(*sound((3, 0), (6, 0.35), (3, 0))), [(2.75, 9.25)])


def test_speech_that_dips_is_not_cut_off():
    near(cut(*sound((5, 0.9), (3, 0.2), (3, 0))), [(0, 8.25)])


def test_a_click_is_not_speech():
    assert cut(*sound((5, 0), (FRAME, 0.9), (5, 0))) == []
    assert cut([], []) == []


def test_a_short_piece_joins_its_neighbour():
    near(cut(*sound((1, 0.9), (2, 0), (8, 0.9))), [(0, 11)])
    near(cut(*sound((1, 0.9), (6, 0), (8, 0.9))), [(0, 1.25), (6.75, 15)])


def test_a_long_piece_is_cut_where_it_is_quietest():
    speech, loudness = sound((100, 0.9))
    dip = round(31 / FRAME)
    loudness[dip:dip + 10] = [0.0] * 10
    pieces = cut(speech, loudness)
    assert pieces[0][1] == pytest.approx(31.16, abs=0.1)
    assert all(end - start <= MOST for start, end in pieces)
    assert all(a[1] == b[0] for a, b in zip(pieces, pieces[1:])) and pieces[-1][1] == pytest.approx(100, abs=0.05)
