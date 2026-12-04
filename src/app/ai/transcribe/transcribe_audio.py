from dataclasses import dataclass
from pathlib import Path

import httpx

from app.ai.gpu import FreeGpu
from app.lib.media import Word

TRANSCRIBE_TIMEOUT = httpx.Timeout(1800, connect=5)


class WhisperUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class Transcript:
    model: str
    words: list[Word]


class TranscribeAudio:
    def __init__(self, url: str, free_gpu: FreeGpu | None = None, transport: httpx.BaseTransport | None = None):
        self.url = url
        self.free_gpu = free_gpu
        self.transport = transport

    def execute(self, audio: Path, language: str | None) -> Transcript:
        if self.free_gpu is not None:
            self.free_gpu.execute()
        try:
            with httpx.Client(base_url=self.url, timeout=TRANSCRIBE_TIMEOUT, transport=self.transport) as client, \
                    audio.open("rb") as content:
                response = client.post("/transcribe", files={"audio": (audio.name, content, "audio/wav")},
                                       data={"language": language or ""})
        except httpx.TransportError as error:
            raise WhisperUnavailable(f"o serviço do Whisper não respondeu ({error})") from error
        if response.status_code == 503:
            raise WhisperUnavailable(f"o Whisper está desligado: {response.json().get('detail')}")
        response.raise_for_status()
        body = response.json()
        return Transcript(body["model"], [Word.from_dict(word) for word in body["words"]])
