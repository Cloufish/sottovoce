from datetime import datetime

from whisperx_transcriber.models import COHERE, WHISPERX, model_for, needed
from whisperx_transcriber.profiles import Profile
from whisperx_transcriber.record import Record
from whisperx_transcriber.settings import Settings
from whisperx_transcriber.worker_client import command


def test_whisperx_takes_the_languages_cohere_does_not_know():
    assert model_for("fr", COHERE) == model_for(None, COHERE) == COHERE
    assert model_for("cs", COHERE) == model_for("fr", WHISPERX) == model_for(None, WHISPERX) == WHISPERX


def test_only_the_models_in_use_are_needed():
    settings = Settings()
    assert needed(settings) == {COHERE: "~/cohere-transcribe"}
    settings.profiles = [Profile("French", "fr"), Profile("Czech", "cs")]
    assert needed(settings) == {COHERE: "~/cohere-transcribe", WHISPERX: "~/whisperx-312"}
    settings.profiles = [Profile("Czech", "cs")]
    assert needed(settings) == {WHISPERX: "~/whisperx-312"}
    settings.model, settings.profiles = WHISPERX, [Profile("French", "fr")]
    assert needed(settings) == {WHISPERX: "~/whisperx-312"}


def test_each_worker_runs_in_its_own_environment():
    assert command(Settings(), COHERE)[-2:] == ["~/cohere-transcribe", "cohere"]
    assert command(Settings(), WHISPERX)[-2:] == ["~/whisperx-312", "whisperx"]


def test_the_record_only_grows(tmp_path):
    file = tmp_path / "data" / "transcribed.txt"
    Record(file).add(datetime(2026, 12, 28, 15, 4), "WhisperX", "fr", "C:\\é.srt")
    Record(file).add(datetime(2026, 12, 29, 9, 0), "Cohere Transcribe", None, "C:\\é.srt")
    assert file.read_text(encoding="utf-8").splitlines() == [
        "Date\tModel\tLanguage\tSubtitles", "2026-12-28 15:04\tWhisperX\tfr\tC:\\é.srt",
        "2026-12-29 09:00\tCohere Transcribe\tauto\tC:\\é.srt"]
