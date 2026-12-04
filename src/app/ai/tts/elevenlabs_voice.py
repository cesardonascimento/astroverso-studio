from dataclasses import dataclass
from decimal import Decimal

import httpx

from app.ai.tts.local_voice import VoiceUnavailable

ELEVENLABS_URL = "https://api.elevenlabs.io"
ELEVENLABS_MODEL = "eleven_flash_v2_5"
USD_PER_THOUSAND_CHARS = Decimal("0.05")
ELEVENLABS_TIMEOUT = httpx.Timeout(120, connect=10)


@dataclass(frozen=True)
class Speech:
    audio: bytes
    model: str
    characters: int
    cost_usd: Decimal


class ElevenLabsVoice:
    def __init__(self, api_key: str, transport: httpx.BaseTransport | None = None):
        self.api_key = api_key
        self.transport = transport

    def execute(self, text: str, voice_id: str, language: str) -> Speech:
        if not self.api_key or not voice_id:
            raise VoiceUnavailable("ElevenLabs sem chave ou sem voz nas Configurações")
        body = {"text": text, "model_id": ELEVENLABS_MODEL, "language_code": language.strip().lower()[:2]}
        try:
            with httpx.Client(base_url=ELEVENLABS_URL, timeout=ELEVENLABS_TIMEOUT, transport=self.transport) as client:
                response = client.post(f"/v1/text-to-speech/{voice_id}", json=body,
                                       params={"output_format": "mp3_44100_128"},
                                       headers={"xi-api-key": self.api_key})
        except httpx.TransportError as error:
            raise VoiceUnavailable(f"a ElevenLabs não respondeu ({error})") from error
        if response.status_code >= 400:
            raise VoiceUnavailable(f"a ElevenLabs recusou o pedido ({response.status_code}): {response.text[:300]}")
        cost = (USD_PER_THOUSAND_CHARS * len(text) / 1000).quantize(Decimal("0.00001"))
        return Speech(response.content, ELEVENLABS_MODEL, len(text), cost)
