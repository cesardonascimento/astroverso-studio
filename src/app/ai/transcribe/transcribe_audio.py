from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import httpx

from app.lib.media import Word
from app.lib.tools import GpuBusy

TRANSCRIBE_TIMEOUT = httpx.Timeout(1800, connect=5)


class TranscriptionUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class Transcript:
    model: str
    words: list[Word]


class TranscribeAudio:
    def __init__(self, url: str, take_gpu: Callable[[], None] | None = None, transport: httpx.BaseTransport | None = None):
        self.url = url
        self.take_gpu = take_gpu
        self.transport = transport

    def execute(self, audio: Path, language: str | None) -> Transcript:
        if self.take_gpu is not None:
            self.take_gpu()
        try:
            with httpx.Client(base_url=self.url, timeout=TRANSCRIBE_TIMEOUT, transport=self.transport) as client, \
                    audio.open("rb") as content:
                response = client.post("/transcribe", files={"audio": (audio.name, content, "audio/wav")},
                                       data={"language": language or ""})
        except httpx.TransportError as error:
            raise TranscriptionUnavailable(f"a ferramenta de transcrição não respondeu ({error})") from error
        if response.status_code == 409:
            raise GpuBusy(response.json().get("detail", "GPU ocupada"))
        if response.status_code == 503:
            raise TranscriptionUnavailable(f"a transcrição está desligada: {response.json().get('detail')}")
        response.raise_for_status()
        body = response.json()
        return Transcript(body["model"], [Word.from_dict(word) for word in body["words"]])
