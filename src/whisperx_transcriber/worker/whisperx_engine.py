"""WhisperX: Whisper large-v3, then a second model that times the words."""

import sys

from .engine import Cancelled, Engine
from .live import newest

MODEL = "large-v3"
DEVICE = "cuda"
COMPUTE_TYPE = "float16"
BATCH_SIZE = 16


class WhisperXEngine(Engine):
    def __init__(self):
        super().__init__()
        self.align_models = {}
        self._heard = ""

    def _load(self) -> None:
        import whisperx
        self.model = whisperx.load_model(MODEL, DEVICE, compute_type=COMPUTE_TYPE)
        # Its progress callback gets only a percentage. Each result passes
        # through here just before that, and otherwise unchanged.
        self.model.postprocess = self._listen_in

    def _listen_in(self, result):
        self._heard = result["text"] if isinstance(result["text"], str) else ""
        return result

    def _align(self, segments, language, audio, progress):
        import whisperx
        if language not in self.align_models:
            self.align_models[language] = whisperx.load_align_model(language_code=language, device=DEVICE)
        model, metadata = self.align_models[language]
        return whisperx.align(segments, model, metadata, audio, DEVICE, return_char_alignments=False,
                              progress_callback=progress)["segments"]

    def _recognise(self, audio, language, progress):
        progress("Transcribing")(0)
        # WhisperX clears this only when a file finishes. After a failed or
        # cancelled one, an auto-detected file would get its language.
        self.model.tokenizer = None
        self._heard = ""
        result = self.model.transcribe(
            audio, batch_size=BATCH_SIZE, language=language,
            progress_callback=lambda percent: progress("Transcribing")(percent, lines=newest(self._heard)))
        segments, language = result["segments"], result.get("language") or language
        if not segments:
            return [], language, False
        progress("Aligning")(0)
        try:
            return self._align(segments, language, audio, progress("Aligning")), language, True
        except Cancelled:
            raise
        except Exception as error:  # no model for this language, or it failed
            print(f"alignment skipped ({error}); using Whisper timestamps", file=sys.stderr)
            return segments, language, False
