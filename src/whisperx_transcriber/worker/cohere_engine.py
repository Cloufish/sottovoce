"""Cohere Transcribe 2.0, which times the words itself."""

from .engine import SAMPLE_RATE, Engine
from .live import Live, newest
from .pieces import FRAME, cut

MODEL = "CohereLabs/cohere-transcribe-2.0"
BATCH_SIZE = 12
STRIPS = 64  # how many parts of a file the pause detector goes through at once
WARM_UP = 32  # frames each part starts early, so the detector has settled


class CohereEngine(Engine):
    batch_size = BATCH_SIZE
    pace = 5.0  # tokens written for each second of speech, corrected as it goes

    def _load(self) -> None:
        import silero_vad
        import torch
        from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor
        self._detector = silero_vad.load_silero_vad()
        self._processor = AutoProcessor.from_pretrained(MODEL)
        self.model = AutoModelForSpeechSeq2Seq.from_pretrained(
            MODEL, device_map="cuda", dtype=torch.bfloat16).eval()

    def _listen(self, audio, progress):
        """How likely each frame is to hold speech, and how loud it is."""
        import numpy as np
        import torch
        size = round(FRAME * SAMPLE_RATE)
        count = -(-len(audio) // size)
        if not count:
            return [], []
        frames = np.zeros((count, size), np.float32)
        frames.reshape(-1)[:len(audio)] = audio
        strips = max(1, min(STRIPS, count // 500))
        length = -(-count // strips)
        padded = np.zeros((WARM_UP + strips * length, size), np.float32)
        padded[WARM_UP:WARM_UP + count] = frames
        speech = np.zeros((strips, length), np.float32)
        self._detector.reset_states()
        with torch.inference_mode():
            for i in range(WARM_UP + length):
                now = torch.from_numpy(padded[np.arange(strips) * length + i])
                likely = self._detector(now, SAMPLE_RATE)
                if i >= WARM_UP:
                    speech[:, i - WARM_UP] = likely[:, 0].numpy()
                if i % 100 == 0:
                    progress(100 * i / (WARM_UP + length))
        return speech.reshape(-1)[:count].tolist(), (frames ** 2).mean(1).tolist()

    def _transcribe(self, audio, pieces, language, say):
        """say(seconds, piece, text) hears what is being written about which
        piece, and roughly how far into it. All pieces are written at once."""
        import torch
        inputs = self._processor.apply_transcription_request(
            [audio[round(start * SAMPLE_RATE):round(end * SAMPLE_RATE)] for start, end in pieces], language=language,
        ).to(self.model.device, dtype=self.model.dtype)
        ends = self.model.generation_config.eos_token_id
        live = Live(lambda tokens: self._processor.tokenizer.decode(tokens, skip_special_tokens=True),
                    ends if isinstance(ends, list) else [ends],
                    lambda steps, row, text: say(steps / self.pace, inputs["audio_chunk_index"][row][0], text))
        with torch.inference_mode():
            out = self.model.generate(**inputs, return_alignment_logits=True, streamer=live)
        self.pace = max(1.0, live.steps / max(end - start for start, end in pieces))
        texts = self._processor.decode(out.sequences, skip_special_tokens=True)
        timed = self._processor.align_word_timestamps(
            texts, out.alignment_logits, inputs["attention_mask"], language=language,
            audio_chunk_index=inputs["audio_chunk_index"])
        return [{"text": text, "start": start, "end": end, "words": [
                    {"word": chunk["text"], "start": start + chunk["timestamp"][0],
                     "end": start + chunk["timestamp"][1]} for chunk in found["chunks"]]}
                for (start, end), text, found in zip(pieces, texts, timed)]

    def _recognise(self, audio, language, progress):
        import torch
        pieces = cut(*self._listen(audio, progress("Finding speech")))
        progress("Transcribing")(0)
        segments, done = [], 0
        while done < len(pieces):
            batch = pieces[done:done + self.batch_size]

            def say(seconds, piece, text):
                share = min(.95, seconds / max(end - start for start, end in batch))
                start, end = batch[piece]
                progress("Transcribing")(100 * (done + share * len(batch)) / len(pieces),
                                         lines=newest(text), at=min(start + seconds, end))
            try:
                segments += self._transcribe(audio, batch, language, say)
            except torch.cuda.OutOfMemoryError:
                if self.batch_size == 1:
                    raise
                self.batch_size //= 2  # something else is using the GPU too
                self._free()
                continue
            done += len(batch)
            progress("Transcribing")(100 * done / len(pieces), lines=newest(segments[-1]["text"]), at=batch[-1][1])
        return segments, language, bool(segments)
