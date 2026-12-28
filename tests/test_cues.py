import pytest

from whisperx_transcriber.worker.cues import build, width


def spoken(text, start=0.0, each=0.3, gap=0.05, pauses=None):
    """A segment whose words follow each other; pauses maps a word's position
    to the silence before it."""
    words, now = [], start
    for i, word in enumerate(text.split()):
        now += (pauses or {}).get(i, 0)
        words.append({"word": word, "start": now, "end": now + each})
        now += each + gap
    return {"text": text, "start": start, "end": now - gap, "words": words}


def texts(cues):
    return [c["text"] for c in cues]


LONG = ("Er ging langsam durch die dunkle Straße und dachte an den Brief, den er am Morgen bekommen hatte, "
        "ohne zu wissen, wer ihn geschrieben haben konnte und warum er gerade jetzt gekommen war.")


def test_limits_hold_and_no_word_is_lost():
    segments = [spoken(LONG), spoken(LONG, start=30.0, each=0.6)]
    cues = build(segments)
    assert " ".join(" ".join(texts(cues)).split()) == LONG + " " + LONG
    for cue in cues:
        lines = cue["text"].split("\n")
        assert len(lines) <= 2 and all(width(line) <= 42 for line in lines)
        assert 0 < cue["end"] - cue["start"] <= 6.0
    assert all(a["end"] <= b["start"] for a, b in zip(cues, cues[1:]))


def test_sentences_get_their_own_subtitle():
    cues = build([spoken("Die alte Frau öffnete langsam die Tür. Draußen stand niemand mehr im Regen.")])
    assert texts(cues) == ["Die alte Frau öffnete langsam die Tür.", "Draußen stand niemand mehr im Regen."]


def test_very_short_sentences_share_one():
    assert texts(build([spoken("Oui. Non. Pas du tout.")])) == ["Oui. Non. Pas du tout."]


def test_a_pause_ends_a_subtitle():
    cues = build([spoken("Das ist der Anfang und hier geht es weiter", pauses={4: 1.5})])
    assert texts(cues) == ["Das ist der Anfang", "und hier geht es weiter"]


def test_breaks_after_punctuation_when_a_sentence_is_too_long():
    first = texts(build([spoken(LONG)]))[0].replace("\n", " ")
    assert first == "Er ging langsam durch die dunkle Straße und dachte an den Brief,"


@pytest.mark.parametrize("text", [
    "Hier habe ich gestern den alten Dr. Müller vor dem Haus gesehen",
    "Nous avons rencontré M. Madeleine devant la grande porte",
    "Wir treffen uns am 3. Oktober vor dem alten Rathaus",
    "Er mag Obst, z. B. Äpfel und Birnen aus dem Garten"])
def test_an_abbreviation_does_not_end_a_sentence(text):
    assert [t.replace("\n", " ") for t in texts(build([spoken(text)]))] == [text]


def test_punctuation_that_stands_alone_stays_with_its_word():
    for text in ("« Bonjour ! »", "— Vraiment ?"):
        cues = build([spoken(text, each=2.0)])
        assert all(any(ch.isalpha() for ch in line) for c in cues for line in c["text"].split("\n"))
        assert " ".join(texts(cues)) == text


def test_words_without_times_get_them_from_their_neighbours():
    segment = spoken("Im Jahr 1815 war er dort")
    for key in ("start", "end"):
        del segment["words"][2][key]
    cue, = build([segment])
    assert cue["text"] == "Im Jahr 1815 war er dort"
    segment = {"text": "1815 kam er", "start": 5.0, "end": 7.0,
               "words": [{"word": "1815"}, {"word": "kam", "start": 6.0, "end": 6.4},
                         {"word": "er", "start": 6.5, "end": 7.0}]}
    assert build([segment])[0]["start"] == 5.0


def test_text_the_aligner_dropped_is_kept():
    segment = spoken("Er kam um acht Uhr")
    del segment["words"][2:4]
    assert texts(build([segment])) == ["Er kam um acht Uhr"]


def test_segments_without_word_times_are_spread_evenly():
    cues = build([{"text": LONG, "start": 10.0, "end": 26.0}])
    assert len(cues) >= 3 and cues[0]["start"] == 10.0 and cues[-1]["end"] == pytest.approx(26.0)
    assert all(c["end"] - c["start"] <= 6.0 for c in cues)


def test_languages_without_spaces():
    text = "彼は静かに部屋を出て、長い廊下を歩いていった。外では雨が降り続いていて、誰もいなかった。"
    words = [{"word": ch, "start": i * 0.2, "end": i * 0.2 + 0.2} for i, ch in enumerate(text)]
    cues = build([{"text": text, "start": 0.0, "end": len(text) * 0.2, "words": words}])
    assert "".join(texts(cues)).replace("\n", "") == text
    lines = [line for c in cues for line in c["text"].split("\n")]
    assert all(width(line) <= 42 for line in lines) and not any(line[0] in "、。" for line in lines)


def test_a_short_word_stays_on_screen_for_a_moment():
    cues = build([spoken("Nein.", each=0.2), spoken("Doch.", start=0.6, each=0.2, pauses={0: 0.4})])
    assert cues[0]["end"] == pytest.approx(1.0) and cues[1]["end"] == pytest.approx(2.0)


def test_nothing_to_show():
    assert build([]) == [] and build([{"text": "  ", "start": 0.0, "end": 1.0}]) == []


def test_a_word_longer_than_a_line():
    word = "Donau" * 12
    assert texts(build([spoken(f"Das Wort {word} ist lang")])).count(word) == 1


def test_times_never_run_backwards():
    segment = {"text": "eins zwei drei", "start": 0.0, "end": 9.0,
               "words": [{"word": "eins", "start": 5.0, "end": 5.3}, {"word": "zwei", "start": 4.0, "end": 4.2},
                         {"word": "drei", "start": 8.0, "end": 8.4}]}
    cues = build([segment, spoken("vier", start=3.0)])
    assert all(c["start"] < c["end"] for c in cues)
    assert all(a["end"] <= b["start"] for a, b in zip(cues, cues[1:]))


def test_a_word_stretched_over_a_silence_is_cut_short():
    cue, = build([{"text": "Ja.", "start": 0.0, "end": 12.0, "words": [{"word": "Ja.", "start": 0.0, "end": 12.0}]}])
    assert cue["end"] == 6.0


def test_fast_speech_stays_up_into_the_silence_after_it():
    first = spoken("Das ging viel zu schnell vorbei, um es mitzulesen.", each=0.1, gap=0.02)
    later = spoken("Danach.", start=20.0)
    assert build([first])[0]["end"] - build([first])[0]["start"] > 2.5
    assert build([first, later])[0]["end"] < 20.0
