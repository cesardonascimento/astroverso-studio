from sqlalchemy import func, update
from sqlalchemy.orm import Session

from app.models import Job, JobState


class ReleaseInterruptedJobs:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> int:
        result = self.session.execute(
            update(Job).where(Job.state == JobState.RUNNING)
            .values(state=JobState.QUEUED, locked_until=None, run_after=func.now(),
                    attempts=func.greatest(Job.attempts - 1, 0)))
        return result.rowcount
