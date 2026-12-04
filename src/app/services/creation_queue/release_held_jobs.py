from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Job, JobState


class ReleaseHeldJobs:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, job_ids: list[int] | None = None, urgent: bool = False) -> int:
        query = select(Job).where(Job.state == JobState.HELD)
        if job_ids is not None:
            query = query.where(Job.id.in_(job_ids))
        jobs = list(self.session.scalars(query))
        for job in jobs:
            job.state = JobState.QUEUED
            job.run_after = func.now()
            job.urgent = urgent
        self.session.flush()
        return len(jobs)
