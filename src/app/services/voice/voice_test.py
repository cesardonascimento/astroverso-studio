from dataclasses import dataclass, field
from typing import BinaryIO

VOICE_TEST_STEP = "voice_test"
VOICE_TEST_TOOL = "tts"
ENGINES = {"local": "Qwen3-TTS (local)", "elevenlabs": "ElevenLabs Flash v2.5"}
AUDIO_TYPES = {"audio/wav": "wav", "audio/x-wav": "wav", "audio/wave": "wav", "audio/mpeg": "mp3",
               "audio/mp3": "mp3", "audio/ogg": "ogg", "audio/flac": "flac", "audio/x-flac": "flac",
               "audio/webm": "webm", "video/webm": "webm", "audio/mp4": "m4a", "audio/x-m4a": "m4a",
               "audio/aac": "aac"}
MAX_TEXT = 2000


class InvalidVoiceTest(ValueError):
    pass


@dataclass
class VoiceTestForm:
    text: str = ""
    language: str = "pt-BR"
    voice: str = ""
    reference_text: str = ""
    engines: list[str] = field(default_factory=lambda: list(ENGINES))
    reference: BinaryIO | None = None
    reference_type: str = ""


def voice_key(job_id: int, name: str) -> str:
    return f"voz-teste/{job_id}/{name}"
