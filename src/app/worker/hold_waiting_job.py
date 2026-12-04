from datetime import timedelta

from sqlalchemy import func

from app.ai.claude import SpendingPaused
from app.lib.tools import GpuBusy
from app.models import Job, JobState

WAITS = {SpendingPaused: timedelta(minutes=30), GpuBusy: timedelta(minutes=5)}


class HoldWaitingJob:
    def execute(self, job: Job, error: Exception) -> bool:
        wait = next((delay for kind, delay in WAITS.items() if isinstance(error, kind)), None)
        if wait is None:
            return False
        job.state = JobState.QUEUED
        job.attempts = max(job.attempts - 1, 0)
        job.locked_until = None
        job.run_after = func.now() + wait
        job.last_error = str(error)
        return True
