from sqlalchemy.orm import Session

from app.dependencies import read_object
from app.lib.storage import ObjectStream
from app.models import Job
from app.services.voice.voice_test import VOICE_TEST_STEP


class OpenVoiceAudio:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, job_id: int, engine: str) -> ObjectStream:
        job = self.session.get(Job, job_id)
        if job is None or job.step != VOICE_TEST_STEP:
            raise LookupError("teste de voz não encontrado")
        key = (job.payload.get("results") or {}).get(engine, {}).get("key")
        if not key:
            raise LookupError("essa voz ainda não foi gerada")
        return read_object().execute(key)
