import copy
import logging
from datetime import timedelta

from sqlalchemy import func

from app.ai.claude import ClaudeCallFailed
from app.lib.database import open_session
from app.worker.hold_waiting_job import HoldWaitingJob
from app.models import GrowthAnalysis, GrowthState, Job, JobState
from app.services.costs import RecordLlmCall
from app.services.growth import REVISE_PATH_STEP, ReviseGrowthPath, RunGrowthAnalysis

log = logging.getLogger(__name__)


class RunGrowthJob:
    def __init__(self, database_url: str):
        self.database_url = database_url

    def execute(self, job_id: int) -> None:
        with open_session(self.database_url) as session:
            job = session.get(Job, job_id)
            revising = job.step == REVISE_PATH_STEP
            if not revising:
                analysis = session.get(GrowthAnalysis, job.growth_analysis_id)
                analysis.state = GrowthState.RUNNING
                analysis.last_error = None
        try:
            with open_session(self.database_url) as session:
                job = session.get(Job, job_id)
                analysis = session.get(GrowthAnalysis, job.growth_analysis_id)
                if revising:
                    ReviseGrowthPath(session).execute(analysis)
                else:
                    RunGrowthAnalysis(session).execute(analysis, job.step)
                job.state = JobState.DONE
                job.locked_until = None
                job.last_error = None
        except Exception as error:
            log.exception("análise de crescimento do job %s falhou", job_id)
            self._register_failure(job_id, error, revising)

    def _register_failure(self, job_id: int, error: Exception, revising: bool) -> None:
        with open_session(self.database_url) as session:
            job = session.get(Job, job_id)
            analysis = session.get(GrowthAnalysis, job.growth_analysis_id)
            if HoldWaitingJob().execute(job, error):
                if not revising:
                    analysis.state = GrowthState.QUEUED
                return
            if isinstance(error, ClaudeCallFailed):
                RecordLlmCall(session).execute(None, job.step, error.usage, growth_analysis=analysis)
            text = (str(error) or repr(error))[:4000]
            job.last_error = text
            job.locked_until = None
            final = getattr(error, "permanent", False) or job.attempts >= job.max_attempts
            if revising:
                self._revision_failed(analysis, text, final)
            else:
                analysis.last_error = text
            if final:
                job.state = JobState.FAILED
                if not revising:
                    analysis.state = GrowthState.FAILED
                return
            job.state = JobState.QUEUED
            job.run_after = func.now() + timedelta(minutes=4 ** (job.attempts - 1))
            if not revising:
                analysis.state = GrowthState.QUEUED

    def _revision_failed(self, analysis: GrowthAnalysis, text: str, final: bool) -> None:
        paths = copy.deepcopy(analysis.paths)
        for path in paths:
            if path.get("revising"):
                path["revision_error"] = text
                if final:
                    path.pop("revising")
        analysis.paths = paths
