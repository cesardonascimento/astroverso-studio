import logging
from functools import lru_cache
from pathlib import Path

from app.ai.whisper.resolve_whisper_model import WhisperChoice
from app.lib.media import Word

log = logging.getLogger(__name__)


@lru_cache
def _load_model(model: str, device: str, compute_type: str):
    from faster_whisper import WhisperModel
    return WhisperModel(model, device=device, compute_type=compute_type)


class TranscribeAudio:
    def __init__(self, choice: WhisperChoice, fallback: WhisperChoice):
        self.choice = choice
        self.fallback = fallback

    def execute(self, audio: Path, language: str | None) -> list[Word]:
        try:
            return self._transcribe(audio, language, self.choice)
        except RuntimeError as error:
            if self.choice.device != "cuda":
                raise
            log.warning("whisper na GPU falhou (%s); usando a CPU com %s", error, self.fallback.model)
            return self._transcribe(audio, language, self.fallback)

    def _transcribe(self, audio: Path, language: str | None, choice: WhisperChoice) -> list[Word]:
        segments, _ = _load_model(choice.model, choice.device, choice.compute_type).transcribe(
            str(audio), language=language.split("-")[0] if language else None, word_timestamps=True,
            vad_filter=True)
        return [Word(word.word.strip(), round(word.start, 3), round(word.end, 3))
                for segment in segments for word in (segment.words or []) if word.word.strip()]
