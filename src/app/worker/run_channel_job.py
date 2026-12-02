import logging
from datetime import timedelta

from sqlalchemy import func

from app.lib.database import open_session
from app.models import Account, Job, JobState
from app.services.thumbnails import CutoutReference, CutoutState

log = logging.getLogger(__name__)


class RunChannelJob:
    def __init__(self, database_url: str):
        self.database_url = database_url

    def execute(self, job_id: int) -> None:
        try:
            with open_session(self.database_url) as session:
                job = session.get(Job, job_id)
                CutoutReference(session).execute(job.payload["account_id"])
                job.state = JobState.DONE
                job.locked_until = None
                job.last_error = None
        except Exception as error:
            log.exception("recorte da referência do job %s falhou", job_id)
            self._register_failure(job_id, error)

    def _register_failure(self, job_id: int, error: Exception) -> None:
        with open_session(self.database_url) as session:
            job = session.get(Job, job_id)
            text = (str(error) or repr(error))[:4000]
            job.last_error = text
            job.locked_until = None
            if job.attempts < job.max_attempts:
                job.state = JobState.QUEUED
                job.run_after = func.now() + timedelta(minutes=4 ** (job.attempts - 1))
                return
            job.state = JobState.FAILED
            account = session.get(Account, job.payload["account_id"])
            if account is not None:
                account.thumbnail_style = {**(account.thumbnail_style or {}), "reference_cutout": CutoutState.FAILED,
                                           "reference_cutout_error": text}
