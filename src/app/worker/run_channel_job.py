import logging
from datetime import timedelta

from sqlalchemy import func

from app.ai.claude import ClaudeCallFailed
from app.lib.database import open_session
from app.worker.hold_waiting_job import HoldWaitingJob
from app.models import Account, Job, JobState
from app.services.costs import RecordLlmCall
from app.services.thumbnails import (CUTOUT_REFERENCE_STEP, LEARN_AB_STEP, SUGGEST_STYLE_STEP, SUGGESTION_KEY,
                                     CutoutReference, CutoutState, LearnFromAbTests, SuggestChannelStyle,
                                     SuggestionState)

log = logging.getLogger(__name__)
CHANNEL_STEPS = (CUTOUT_REFERENCE_STEP, SUGGEST_STYLE_STEP, LEARN_AB_STEP)


class RunChannelJob:
    def __init__(self, database_url: str):
        self.database_url = database_url

    def execute(self, job_id: int) -> None:
        try:
            with open_session(self.database_url) as session:
                job = session.get(Job, job_id)
                if job.step == SUGGEST_STYLE_STEP:
                    SuggestChannelStyle(session).execute(job.payload["account_id"])
                elif job.step == LEARN_AB_STEP:
                    LearnFromAbTests(session).execute(job.payload["account_id"])
                else:
                    CutoutReference(session).execute(job.payload["account_id"])
                job.state = JobState.DONE
                job.locked_until = None
                job.last_error = None
        except Exception as error:
            log.exception("job de canal %s falhou", job_id)
            self._register_failure(job_id, error)

    def _register_failure(self, job_id: int, error: Exception) -> None:
        with open_session(self.database_url) as session:
            job = session.get(Job, job_id)
            if HoldWaitingJob().execute(job, error):
                return
            if isinstance(error, ClaudeCallFailed):
                RecordLlmCall(session).execute(None, job.step, error.usage)
            text = (str(error) or repr(error))[:4000]
            job.last_error = text
            job.locked_until = None
            if job.attempts < job.max_attempts and not getattr(error, "permanent", False):
                job.state = JobState.QUEUED
                job.run_after = func.now() + timedelta(minutes=4 ** (job.attempts - 1))
                return
            job.state = JobState.FAILED
            account = session.get(Account, job.payload["account_id"])
            if account is None or job.step == LEARN_AB_STEP:
                return
            if job.step == SUGGEST_STYLE_STEP:
                failed = {"state": SuggestionState.FAILED, "error": text}
                account.thumbnail_style = {**(account.thumbnail_style or {}), SUGGESTION_KEY: failed}
            else:
                account.thumbnail_style = {**(account.thumbnail_style or {}), "reference_cutout": CutoutState.FAILED,
                                           "reference_cutout_error": text}
