import logging
from datetime import timedelta

from sqlalchemy import func

from app.ai.claude import ClaudeCallFailed
from app.lib.database import open_session
from app.worker.hold_waiting_job import HoldWaitingJob
from app.models import AccountPlan, Job, JobState, PlanState
from app.services.costs import RecordLlmCall
from app.services.growth import DraftAccountPlan

log = logging.getLogger(__name__)


class RunAccountPlanJob:
    def __init__(self, database_url: str):
        self.database_url = database_url

    def execute(self, job_id: int) -> None:
        try:
            with open_session(self.database_url) as session:
                job = session.get(Job, job_id)
                DraftAccountPlan(session).execute(session.get(AccountPlan, job.account_plan_id))
                job.state = JobState.DONE
                job.locked_until = None
                job.last_error = None
        except Exception as error:
            log.exception("plano da conta do job %s falhou", job_id)
            self._register_failure(job_id, error)

    def _register_failure(self, job_id: int, error: Exception) -> None:
        with open_session(self.database_url) as session:
            job = session.get(Job, job_id)
            if HoldWaitingJob().execute(job, error):
                return
            plan = session.get(AccountPlan, job.account_plan_id)
            if isinstance(error, ClaudeCallFailed):
                RecordLlmCall(session).execute(None, job.step, error.usage, account_plan=plan)
            text = (str(error) or repr(error))[:4000]
            job.last_error = text
            job.locked_until = None
            plan.last_error = text
            if getattr(error, "permanent", False) or job.attempts >= job.max_attempts:
                job.state = JobState.FAILED
                plan.state = PlanState.FAILED
                return
            job.state = JobState.QUEUED
            job.run_after = func.now() + timedelta(minutes=4 ** (job.attempts - 1))
