import logging
from datetime import timedelta

from sqlalchemy import func

from app.ai.claude import ClaudeCallFailed
from app.lib.database import open_session
from app.worker.hold_waiting_job import HoldWaitingJob
from app.models import Job, JobState, Study, StudyState
from app.services.costs import RecordLlmCall
from app.services.studies import RunStudy

log = logging.getLogger(__name__)


class RunStudyJob:
    def __init__(self, database_url: str):
        self.database_url = database_url

    def execute(self, job_id: int) -> None:
        with open_session(self.database_url) as session:
            study = session.get(Study, session.get(Job, job_id).study_id)
            study.state = StudyState.RUNNING
            study.last_error = None
        try:
            with open_session(self.database_url) as session:
                job = session.get(Job, job_id)
                RunStudy(session).execute(session.get(Study, job.study_id))
                job.state = JobState.DONE
                job.locked_until = None
                job.last_error = None
        except Exception as error:
            log.exception("estudo do job %s falhou", job_id)
            self._register_failure(job_id, error)

    def _register_failure(self, job_id: int, error: Exception) -> None:
        with open_session(self.database_url) as session:
            job = session.get(Job, job_id)
            if HoldWaitingJob().execute(job, error):
                session.get(Study, job.study_id).state = StudyState.QUEUED
                return
            study = session.get(Study, job.study_id)
            if isinstance(error, ClaudeCallFailed):
                RecordLlmCall(session).execute(None, f"study.{study.view}", error.usage, study)
            text = (str(error) or repr(error))[:4000]
            job.last_error = text
            job.locked_until = None
            study.last_error = text
            if getattr(error, "permanent", False) or job.attempts >= job.max_attempts:
                job.state = JobState.FAILED
                study.state = StudyState.FAILED
                return
            job.state = JobState.QUEUED
            job.run_after = func.now() + timedelta(minutes=4 ** (job.attempts - 1))
            study.state = StudyState.QUEUED
