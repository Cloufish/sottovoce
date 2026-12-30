import json
import os
import queue
import sys
import threading
import types

import pytest

from whisperx_transcriber.worker import cohere_engine as cohere_module, engine as engine_module
from whisperx_transcriber.worker.cohere_engine import CohereEngine
from whisperx_transcriber.worker.engine import Cancelled, Engine, choose_track
from whisperx_transcriber.worker.main import Unreachable, make_engine, make_resolver, serve
from whisperx_transcriber.worker.whisperx_engine import WhisperXEngine
from whisperx_transcriber.mounts import Mount


class FakeEngine:
    def __init__(self):
        self.calls = []
        self.gate = None

    def transcribe(self, path, language, overwrite, report):
        self.calls.append((path, language, overwrite))
        if "bad" in path:
            raise RuntimeError("broken file")
        if "exists" in path and not overwrite:
            return None
        report("started", track=None, track_language=None)
        if self.gate:
            self.gate(report)
        report("progress", stage="Transcribing", percent=50.0)
        return {"subtitles": 2, "seconds": 60.0, "took": 1.0, "language": "fr", "aligned": True}


def run(commands, engine=None, resolve=lambda p: p):
    engine, sent = engine or FakeEngine(), []
    lines = [c if isinstance(c, str) else json.dumps(c) for c in commands]
    serve(iter(lines), sent.append, engine, resolve)
    return sent, engine


def job(i, path, **extra):
    return {"cmd": "transcribe", "id": i, "path": path, "language": "fr", "overwrite": False, **extra}


def test_events_in_order():
    sent, engine = run([job(1, "a")])
    assert [(e["event"], e.get("id")) for e in sent] == [
        ("ready", None), ("started", 1), ("progress", 1), ("done", 1)]
    assert sent[-1]["subtitles"] == 2 and engine.calls == [("a", "fr", False)]


def test_a_failure_does_not_stop_the_loop():
    sent, _ = run([job(1, "bad"), "not json", "[]", '{"cmd":"what"}', job(2, "b")])
    assert [(e["event"], e.get("id")) for e in sent if e["event"] in ("failed", "done")] == [
        ("failed", 1), ("done", 2)]
    assert "broken file" in next(e for e in sent if e["event"] == "failed")["reason"]


def test_existing_subtitles_are_skipped_unless_told_otherwise():
    sent, _ = run([job(1, "exists"), job(2, "exists", overwrite=True)])
    assert [e["event"] for e in sent if e["event"] in ("skipped", "done")] == ["skipped", "done"]


def test_the_end_of_input_ends_the_loop():
    ended = []
    serve(iter([]), lambda m: None, FakeEngine(), lambda p: p, on_end=lambda: ended.append(1))
    assert ended == [1]


def test_cancel_stops_the_running_file():
    lines, sent, started = queue.Queue(), [], threading.Event()
    engine = FakeEngine()

    def gate(report):
        started.set()
        for _ in range(500):
            report("progress", stage="Transcribing", percent=1.0)
            threading.Event().wait(0.01)

    engine.gate = gate
    thread = threading.Thread(target=serve, args=(iter(lines.get, None), sent.append, engine, lambda p: p))
    thread.start()
    lines.put(json.dumps(job(1, "a")))
    assert started.wait(5)
    lines.put(json.dumps({"cmd": "cancel", "id": 1}))
    lines.put(None)
    thread.join(5)
    assert not thread.is_alive() and sent[-1] == {"event": "cancelled", "id": 1}


def test_unreachable_names_the_mount_point():
    def resolve(path):
        raise Unreachable("/media/media")
    sent, _ = run([job(1, "a")], resolve=resolve)
    assert sent[-1] == {"event": "unreachable", "id": 1, "mount_point": "/media/media"}


def test_resolver():
    share, drive = Mount(r"\\nas\media", "/media/media"), Mount("C:\\", "/mnt/c")
    resolve = make_resolver(lambda: [drive], lambda: [share])
    assert resolve(r"C:\a.mp3") == "/mnt/c/a.mp3"
    with pytest.raises(Unreachable) as error:
        resolve(r"\\nas\media\a.mp3")
    assert error.value.mount_point == "/media/media"
    with pytest.raises(Unreachable) as error:
        resolve(r"G:\a.mp3")
    assert error.value.mount_point is None


def stream(language=None, default=0):
    return {"tags": {"language": language} if language else {}, "disposition": {"default": default}}


def test_audio_track_choice():
    english, french, french2 = stream("eng", 1), stream("fre"), stream("fra", 1)
    assert choose_track([english, french], "fr") == (1, "fre")
    assert choose_track([english, french, french2], "fr") == (2, "fra")
    assert choose_track([english, stream("ger")], "fr") == (None, None)
    assert choose_track([french], "fr") == (None, None)
    assert choose_track([english, french], None) == (None, None)
    assert choose_track([english, {}], "fr") == (None, None)


class FakeModel:
    def __init__(self):
        self.tokenizer = None
        self.seen = []

    def transcribe(self, audio, batch_size, language, progress_callback):
        self.seen.append(self.tokenizer)
        self.tokenizer = types.SimpleNamespace(language_code=language or "de")
        progress_callback(50.0)
        self.tokenizer = None
        return {"segments": [{"start": 0.0, "end": 1.0, "text": "a"}], "language": language or "de"}


@pytest.fixture
def audio(monkeypatch):
    """A second of audio in every file."""
    monkeypatch.setattr(engine_module, "audio_streams", lambda path: [stream()])
    monkeypatch.setattr(engine_module, "load_audio", lambda path, track: [0] * 16000)
    monkeypatch.setattr(Engine, "_free", lambda self: None)


@pytest.fixture
def engine(monkeypatch, audio):
    engine = WhisperXEngine()
    engine.model = FakeModel()
    monkeypatch.setattr(engine, "_align", lambda segments, language, audio, progress: segments)
    return engine


def ignore(kind, **fields):
    pass


def test_engine_writes_the_srt(engine, tmp_path):
    result = engine.transcribe(str(tmp_path / "a.mp3"), "fr", False, ignore)
    assert result["subtitles"] == 1 and result["seconds"] == 1.0 and result["aligned"]
    assert (tmp_path / "a.srt").read_text(encoding="utf-8").startswith("1\n00:00:00,000")


def test_whisperx_tells_what_it_has_heard(engine, tmp_path, monkeypatch):
    loaded = FakeModel()
    monkeypatch.setitem(sys.modules, "whisperx", types.SimpleNamespace(load_model=lambda *a, **k: loaded))

    def transcribe(audio, batch_size, language, progress_callback):
        for percent, text in ((50.0, " Il partit,"), (100.0, " et ne revint pas.")):
            assert loaded.postprocess({"text": text, "avg_logprob": 0}) == {"text": text, "avg_logprob": 0}
            progress_callback(percent)
        return {"segments": [{"start": 0.0, "end": 1.0, "text": "a"}], "language": "fr"}
    loaded.transcribe, engine.model, seen = transcribe, None, []
    engine.transcribe(str(tmp_path / "a.mp3"), "fr", False, lambda kind, **f: seen.append((f.get("percent"), f.get("lines"))))
    assert (50.0, ["Il partit,"]) in seen and (100.0, ["et ne revint pas."]) in seen


def test_engine_keeps_existing_subtitles(engine, tmp_path):
    (tmp_path / "a.srt").write_text("mine")
    assert engine.transcribe(str(tmp_path / "a.mp3"), "fr", False, ignore) is None
    assert (tmp_path / "a.srt").read_text() == "mine"
    assert engine.transcribe(str(tmp_path / "a.mp3"), "fr", True, ignore)
    assert (tmp_path / "a.srt").read_text() != "mine"


def test_language_does_not_carry_over_after_a_cancel(engine, tmp_path):
    def cancel(kind, **fields):
        if kind == "progress" and fields["percent"] == 50.0:
            raise Cancelled
    with pytest.raises(Cancelled):
        engine.transcribe(str(tmp_path / "a.mp3"), "fr", False, cancel)
    assert engine.model.tokenizer is not None  # WhisperX leaves it behind
    result = engine.transcribe(str(tmp_path / "b.mp3"), None, False, ignore)
    assert engine.model.seen == [None, None] and result["language"] == "de"
    assert not (tmp_path / "a.srt").exists()


def test_failed_alignment_falls_back(engine, tmp_path, monkeypatch):
    def fail(*args):
        raise ValueError("No default align-model for language: la")
    monkeypatch.setattr(engine, "_align", fail)
    result = engine.transcribe(str(tmp_path / "a.mp3"), "la", False, ignore)
    assert result["aligned"] is False and (tmp_path / "a.srt").exists()


def test_cancel_during_alignment_is_not_swallowed(engine, tmp_path, monkeypatch):
    def cancelled(*args):
        raise Cancelled
    monkeypatch.setattr(engine, "_align", cancelled)
    with pytest.raises(Cancelled):
        engine.transcribe(str(tmp_path / "a.mp3"), "fr", False, ignore)
    assert not (tmp_path / "a.srt").exists()


def test_file_without_audio(engine, tmp_path, monkeypatch):
    monkeypatch.setattr(engine_module, "audio_streams", lambda path: [])
    with pytest.raises(RuntimeError, match="No audio track"):
        engine.transcribe(str(tmp_path / "a.mkv"), "fr", False, ignore)


def test_text_is_handed_over_when_it_cannot_be_written(engine, tmp_path):
    (tmp_path / "a.srt.part").mkdir()
    result = engine.transcribe(str(tmp_path / "a.mp3"), "fr", False, ignore)
    assert result["unsaved"].endswith("a\n") and not (tmp_path / "a.srt").exists()


class OutOfMemory(Exception):
    pass


@pytest.fixture
def cohere(monkeypatch, audio):
    """Cohere with 30 pieces of ten seconds, on a GPU with room for four."""
    fake = types.SimpleNamespace(cuda=types.SimpleNamespace(OutOfMemoryError=OutOfMemory))
    monkeypatch.setitem(sys.modules, "torch", fake)
    monkeypatch.setattr(cohere_module, "cut", lambda speech, loudness: [(i * 10.0, i * 10.0 + 9) for i in range(30)])
    engine = CohereEngine()
    engine.model, engine.room, engine.batches = object(), 4, []
    monkeypatch.setattr(engine, "_listen", lambda audio, progress: ([], []))

    def transcribe(audio, pieces, language, say):
        if len(pieces) > engine.room:
            raise OutOfMemory
        engine.batches.append(len(pieces))
        say(3.0, 0, f"Satz{pieces[0][0]:.0f}")
        say(99.0, len(pieces) - 1, "viel später")
        return [{"text": f"Satz{start:.0f}!", "start": start, "end": end} for start, end in pieces]

    monkeypatch.setattr(engine, "_transcribe", transcribe)
    return engine


def test_cohere_takes_smaller_batches_when_the_gpu_is_full(cohere, tmp_path):
    seen = []
    result = cohere.transcribe(str(tmp_path / "a.mp3"), "de", False, lambda kind, **f: seen.append(f.get("percent")))
    text = (tmp_path / "a.srt").read_text(encoding="utf-8")
    assert result["aligned"] and all(f"Satz{i * 10}!" in text for i in range(30))
    assert max(cohere.batches) == 3
    cohere.room = 0
    with pytest.raises(OutOfMemory):
        cohere.transcribe(str(tmp_path / "b.mp3"), "de", False, ignore)


def test_cohere_tells_what_it_is_writing(cohere, tmp_path):
    seen = []
    cohere.transcribe(str(tmp_path / "a.mp3"), "de", False, lambda kind, **f: seen.append(f))
    heard = [f for f in seen if "lines" in f]
    assert (heard[0]["lines"], heard[0]["at"]) == (["Satz0"], 3.0)
    assert (heard[1]["lines"], heard[1]["at"]) == (["viel später"], 29.0)  # never past the piece's end
    assert (heard[2]["lines"], heard[2]["at"]) == (["Satz20!"], 29.0)
    percents = [f["percent"] for f in seen if f.get("stage") == "Transcribing"]
    assert percents == sorted(percents) and percents[-1] == 100


def test_cohere_can_be_cancelled_while_it_writes(cohere, tmp_path):
    def cancel(kind, **fields):
        if "lines" in fields:
            raise Cancelled
    with pytest.raises(Cancelled):
        cohere.transcribe(str(tmp_path / "a.mp3"), None, False, cancel)
    assert len(cohere.batches) == 1 and not (tmp_path / "a.srt").exists()


def test_cohere_stops_between_batches(cohere, tmp_path):
    def cancel(kind, **fields):
        if fields.get("percent", 0) > 20:
            raise Cancelled
    with pytest.raises(Cancelled):
        cohere.transcribe(str(tmp_path / "a.mp3"), None, False, cancel)
    assert len(cohere.batches) < 4 and not (tmp_path / "a.srt").exists()


def test_silence_makes_an_empty_file(cohere, tmp_path, monkeypatch):
    monkeypatch.setattr(cohere_module, "cut", lambda speech, loudness: [])
    result = cohere.transcribe(str(tmp_path / "a.mp3"), None, False, ignore)
    assert result["subtitles"] == 0 and result["language"] is None and (tmp_path / "a.srt").exists()


def test_make_engine(monkeypatch):
    monkeypatch.setattr(os, "environ", {})
    assert type(make_engine("whisperx")) is WhisperXEngine and os.environ == {}
    assert type(make_engine("cohere")) is CohereEngine and os.environ["HF_HUB_OFFLINE"] == "1"
