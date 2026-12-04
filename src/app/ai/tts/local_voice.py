from typing import Callable

import httpx

from app.lib.tools import GpuBusy

TTS_TIMEOUT = httpx.Timeout(900, connect=5)


class VoiceUnavailable(RuntimeError):
    pass


class LocalVoice:
    def __init__(self, url: str, take_gpu: Callable[[], None] | None = None,
                 transport: httpx.BaseTransport | None = None):
        self.url = url
        self.take_gpu = take_gpu
        self.transport = transport

    def execute(self, text: str, language: str, voice: str = "", reference: bytes | None = None,
                reference_text: str = "") -> bytes:
        if self.take_gpu is not None:
            self.take_gpu()
        files = {"reference": ("referencia", reference, "application/octet-stream")} if reference else None
        data = {"text": text, "language": language, "voice": voice, "reference_text": reference_text}
        try:
            with httpx.Client(base_url=self.url, timeout=TTS_TIMEOUT, transport=self.transport) as client:
                response = client.post("/speak", data=data, files=files)
        except httpx.TransportError as error:
            raise VoiceUnavailable(f"a ferramenta de voz não respondeu ({error})") from error
        if response.status_code == 409:
            raise GpuBusy(response.json().get("detail", "GPU ocupada"))
        if response.status_code in (422, 503):
            raise VoiceUnavailable(response.json().get("detail", "voz local desligada"))
        if response.status_code >= 400:
            raise VoiceUnavailable(f"a ferramenta de voz falhou ({response.status_code}): {response.text[:300]}")
        return response.content
