"""WhisperX: Whisper large-v3, then a second model that times the words."""

import sys

from .engine import Cancelled, Engine

MODEL = "large-v3"
DEVICE = "cuda"
COMPUTE_TYPE = "float16"
BATCH_SIZE = 16


class WhisperXEngine(Engine):
    def __init__(self):
        super().__init__()
        self.align_models = {}

    def _load(self) -> None:
        import whisperx
        self.model = whisperx.load_model(MODEL, DEVICE, compute_type=COMPUTE_TYPE)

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
        result = self.model.transcribe(audio, batch_size=BATCH_SIZE, language=language,
                                       progress_callback=progress("Transcribing"))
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
