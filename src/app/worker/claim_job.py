from datetime import timedelta

from sqlalchemy import and_, func, not_, or_, select
from sqlalchemy.orm import Session

from app.models import Job, JobState

LEASES = {"main": timedelta(minutes=60), "research": timedelta(hours=26)}


def research_jobs():
    return and_(Job.thumbnail_id.is_(None),
                or_(Job.study_id.is_not(None), Job.growth_analysis_id.is_not(None), Job.account_plan_id.is_not(None)))


class ClaimJob:
    def __init__(self, session: Session, lane: str = "main"):
        self.session = session
        self.lane = lane

    def execute(self) -> Job | None:
        now = func.now()
        in_lane = research_jobs() if self.lane == "research" else not_(research_jobs())
        job = self.session.scalars(
            select(Job)
            .where(in_lane, or_(and_(Job.state == JobState.QUEUED, Job.run_after <= now),
                                and_(Job.state == JobState.RUNNING, Job.locked_until < now)))
            .order_by(Job.id).limit(1).with_for_update(skip_locked=True)).first()
        if job is None:
            return None
        job.state = JobState.RUNNING
        job.attempts += 1
        job.locked_until = now + LEASES[self.lane]
        return job
