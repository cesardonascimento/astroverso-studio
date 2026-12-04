import time
from io import BytesIO
from decimal import Decimal

from sqlalchemy.orm import Session

from app.ai.tts import VoiceUnavailable
from app.dependencies import elevenlabs_voice, local_voice, read_object, spending_guard, upload_file
from app.models import Job, LlmCall
from app.services.settings import studio_settings
from app.services.tools import tool_ready
from app.services.voice.voice_test import VOICE_TEST_STEP, voice_key


class RunVoiceTest:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, job: Job) -> str:
        payload = dict(job.payload)
        results = dict(payload.get("results") or {})
        for engine in payload["engines"]:
            if engine in results:
                continue
            started = time.monotonic()
            try:
                key, cost = self._speak(job.id, engine, payload)
                results[engine] = {"key": key, "seconds": round(time.monotonic() - started, 1),
                                   "cost_usd": str(cost)}
            except VoiceUnavailable as error:
                results[engine] = {"error": str(error)}
            job.payload = {**payload, "results": dict(results)}
            self.session.flush()
        made = sum(1 for result in results.values() if result.get("key"))
        return f"{made} voz(es) gerada(s)"

    def _speak(self, job_id: int, engine: str, payload: dict) -> tuple[str, Decimal]:
        if engine == "local":
            if not tool_ready("tts"):
                raise VoiceUnavailable("a ferramenta de voz local não está pronta (precisa de uma GPU NVIDIA)")
            reference = self._reference(payload)
            audio = local_voice().execute(payload["text"], payload["language"], payload["voice"], reference,
                                          payload["reference_text"])
            return upload_file().execute(audio_stream(audio), voice_key(job_id, "local.wav"), "audio/wav"), Decimal(0)
        config = studio_settings()
        spending_guard()
        speech = elevenlabs_voice().execute(payload["text"], config.elevenlabs_voice_id, payload["language"])
        self.session.add(LlmCall(step=VOICE_TEST_STEP, model=speech.model, input_tokens=speech.characters,
                                 cost_usd=speech.cost_usd, ok=True))
        key = upload_file().execute(audio_stream(speech.audio), voice_key(job_id, "elevenlabs.mp3"), "audio/mpeg")
        return key, speech.cost_usd

    def _reference(self, payload: dict) -> bytes | None:
        if not payload.get("reference_key"):
            return None
        return b"".join(read_object().execute(payload["reference_key"]).chunks)


def audio_stream(audio: bytes) -> BytesIO:
    return BytesIO(audio)
