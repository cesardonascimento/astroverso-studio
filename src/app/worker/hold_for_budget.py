from datetime import timedelta

from sqlalchemy import func

from app.ai.claude import SpendingPaused
from app.models import Job, JobState

BUDGET_WAIT = timedelta(minutes=30)


class HoldForBudget:
    def execute(self, job: Job, error: Exception) -> bool:
        if not isinstance(error, SpendingPaused):
            return False
        job.state = JobState.QUEUED
        job.attempts = max(job.attempts - 1, 0)
        job.locked_until = None
        job.run_after = func.now() + BUDGET_WAIT
        job.last_error = str(error)
        return True
