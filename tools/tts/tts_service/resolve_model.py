from dataclasses import dataclass

MIN_VRAM_MB = 6000
NEEDED_MB = 5000
DESIGN_MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
CLONE_MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"
LANGUAGES = {"pt": "Portuguese", "en": "English", "es": "Spanish", "fr": "French", "de": "German", "it": "Italian",
             "ru": "Russian", "ja": "Japanese", "ko": "Korean", "zh": "Chinese"}


@dataclass(frozen=True)
class TtsChoice:
    ready: bool
    reason: str


class ResolveTtsModel:
    def execute(self, vram_mb: int | None) -> TtsChoice:
        if vram_mb is None:
            return TtsChoice(False, "sem GPU NVIDIA: a voz local fica desligada")
        if vram_mb < MIN_VRAM_MB:
            return TtsChoice(False, f"a placa tem {vram_mb} MB de VRAM; a voz local pede {MIN_VRAM_MB} MB")
        return TtsChoice(True, f"{vram_mb} MB de VRAM na placa")


def language_name(code: str) -> str:
    name = LANGUAGES.get(code.strip().lower()[:2])
    if name is None:
        raise ValueError(f"idioma sem suporte no Qwen3-TTS: {code}")
    return name
