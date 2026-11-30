import logging
from datetime import timedelta

from sqlalchemy import func

from app.ai.claude import ClaudeCallFailed
from app.lib.database import open_session
from app.models import GrowthAnalysis, GrowthState, Job, JobState
from app.services.costs import RecordLlmCall
from app.services.growth import RunGrowthAnalysis

log = logging.getLogger(__name__)


class RunGrowthJob:
    def __init__(self, database_url: str):
        self.database_url = database_url

    def execute(self, job_id: int) -> None:
        with open_session(self.database_url) as session:
            analysis = session.get(GrowthAnalysis, session.get(Job, job_id).growth_analysis_id)
            analysis.state = GrowthState.RUNNING
            analysis.last_error = None
        try:
            with open_session(self.database_url) as session:
                job = session.get(Job, job_id)
                RunGrowthAnalysis(session).execute(session.get(GrowthAnalysis, job.growth_analysis_id), job.step)
                job.state = JobState.DONE
                job.locked_until = None
                job.last_error = None
        except Exception as error:
            log.exception("análise de crescimento do job %s falhou", job_id)
            self._register_failure(job_id, error)

    def _register_failure(self, job_id: int, error: Exception) -> None:
        with open_session(self.database_url) as session:
            job = session.get(Job, job_id)
            analysis = session.get(GrowthAnalysis, job.growth_analysis_id)
            if isinstance(error, ClaudeCallFailed):
                RecordLlmCall(session).execute(None, job.step, error.usage, growth_analysis=analysis)
            text = (str(error) or repr(error))[:4000]
            job.last_error = text
            job.locked_until = None
            analysis.last_error = text
            if getattr(error, "permanent", False) or job.attempts >= job.max_attempts:
                job.state = JobState.FAILED
                analysis.state = GrowthState.FAILED
                return
            job.state = JobState.QUEUED
            job.run_after = func.now() + timedelta(minutes=4 ** (job.attempts - 1))
            analysis.state = GrowthState.QUEUED
