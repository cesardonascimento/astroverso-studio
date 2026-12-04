import io
from dataclasses import dataclass

from tts_service.keep_model import KeepModel
from tts_service.resolve_model import CLONE_MODEL, DESIGN_MODEL


class ReferenceUnreadable(ValueError):
    pass


@dataclass(frozen=True)
class Reference:
    audio: bytes
    text: str


def load_speaker(key: tuple):
    import torch
    from qwen_tts import Qwen3TTSModel
    return Qwen3TTSModel.from_pretrained(key[1], device_map="cuda:0", dtype=torch.bfloat16, attn_implementation="sdpa")


def read_reference(reference: Reference):
    import soundfile
    try:
        samples, rate = soundfile.read(io.BytesIO(reference.audio), dtype="float32", always_2d=False)
    except (RuntimeError, ValueError) as error:
        raise ReferenceUnreadable(f"o áudio de referência não pôde ser lido ({error})") from error
    if samples.ndim > 1:
        samples = samples.mean(axis=1)
    return samples, rate


def wav_bytes(samples, rate: int) -> bytes:
    import soundfile
    buffer = io.BytesIO()
    soundfile.write(buffer, samples, rate, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


class Speak:
    def __init__(self, keeper: KeepModel):
        self.keeper = keeper

    def execute(self, text: str, language: str, voice: str, reference: Reference | None) -> bytes:
        if reference is None:
            return self.keeper.execute(("design", DESIGN_MODEL), lambda model: wav_bytes(
                *self._first(model.generate_voice_design(text=text, language=language, instruct=voice))))
        audio = read_reference(reference)
        options = {"ref_text": reference.text} if reference.text else {"x_vector_only_mode": True}
        return self.keeper.execute(("clone", CLONE_MODEL), lambda model: wav_bytes(
            *self._first(model.generate_voice_clone(text=text, language=language, ref_audio=audio, **options))))

    def _first(self, result) -> tuple:
        wavs, rate = result
        return wavs[0], rate
