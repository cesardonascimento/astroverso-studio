import logging
from datetime import timedelta
from pathlib import Path

from sqlalchemy import func

from app.lib.database import open_session
from app.models import Job, JobState
from app.services.voice import RunVoiceTest
from app.worker.hold_waiting_job import HoldWaitingJob

log = logging.getLogger(__name__)


class RunVoiceJob:
    def __init__(self, database_url: str, workspace: Path):
        self.database_url = database_url
        self.workspace = workspace

    def execute(self, job_id: int) -> None:
        try:
            with open_session(self.database_url) as session:
                job = session.get(Job, job_id)
                RunVoiceTest(session, self.workspace).execute(job)
                job.state = JobState.DONE
                job.locked_until = None
                job.last_error = None
        except Exception as error:
            log.exception("teste de voz %s falhou", job_id)
            self._register_failure(job_id, error)

    def _register_failure(self, job_id: int, error: Exception) -> None:
        with open_session(self.database_url) as session:
            job = session.get(Job, job_id)
            if HoldWaitingJob().execute(job, error):
                return
            job.last_error = (str(error) or repr(error))[:4000]
            job.locked_until = None
            if job.attempts < job.max_attempts:
                job.state = JobState.QUEUED
                job.run_after = func.now() + timedelta(minutes=4 ** (job.attempts - 1))
                return
            job.state = JobState.FAILED
