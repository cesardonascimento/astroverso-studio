from sqlalchemy.orm import Session

from app.dependencies import upload_file
from app.models import Job
from app.services.jobs import EnqueueJob
from app.services.voice.voice_test import (AUDIO_TYPES, ENGINES, MAX_TEXT, VOICE_TEST_STEP, InvalidVoiceTest,
                                           VoiceTestForm, voice_key)


class RequestVoiceTest:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, form: VoiceTestForm) -> Job:
        text = form.text.strip()
        if not text or len(text) > MAX_TEXT:
            raise InvalidVoiceTest(f"escreva um texto de 1 a {MAX_TEXT} caracteres")
        engines = [engine for engine in form.engines if engine in ENGINES]
        if not engines:
            raise InvalidVoiceTest("escolha ao menos uma voz para testar")
        extension = (AUDIO_TYPES.get(form.reference_type.split(";")[0].strip().lower())
                     if form.reference is not None else None)
        if form.reference is not None and extension is None:
            raise InvalidVoiceTest("o áudio de referência precisa ser WAV, MP3, OGG, FLAC, M4A ou WebM")
        if "local" in engines and form.reference is None and not form.voice.strip():
            raise InvalidVoiceTest("para a voz local, descreva a voz ou mande um áudio de referência")
        payload = {"text": text, "language": form.language.strip() or "pt-BR", "voice": form.voice.strip(),
                   "reference_text": form.reference_text.strip(), "engines": engines, "results": {}}
        job = EnqueueJob(self.session).execute(None, VOICE_TEST_STEP, payload=payload, urgent=True)
        self.session.flush()
        if form.reference is not None:
            key = upload_file().execute(form.reference, voice_key(job.id, f"referencia.{extension}"),
                                        form.reference_type)
            job.payload = {**payload, "reference_key": key}
        return job
