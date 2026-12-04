from dataclasses import asdict, dataclass
from pathlib import Path

from transcribe_service.keep_model import KeepModel
from transcribe_service.resolve_model import WhisperChoice


@dataclass(frozen=True)
class Word:
    text: str
    start: float
    end: float


def load_whisper(key: tuple):
    from faster_whisper import WhisperModel
    model, compute_type = key
    return WhisperModel(model, device="cuda", compute_type=compute_type)


class Transcribe:
    def __init__(self, keeper: KeepModel):
        self.keeper = keeper

    def execute(self, audio: Path, language: str | None, choice: WhisperChoice) -> list[dict]:
        code = language.split("-")[0] if language else None
        return self.keeper.execute((choice.model, choice.compute_type), lambda model: self._words(model, audio, code))

    def _words(self, model, audio: Path, language: str | None) -> list[dict]:
        segments, _ = model.transcribe(str(audio), language=language, word_timestamps=True, vad_filter=True)
        return [asdict(Word(word.word.strip(), round(word.start, 3), round(word.end, 3)))
                for segment in segments for word in (segment.words or []) if word.word.strip()]
