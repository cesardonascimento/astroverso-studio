from datetime import timedelta

from sqlalchemy import and_, case, func, literal, not_, or_, select
from sqlalchemy.orm import Session

from app.models import Job, JobState
from app.worker.gpu_steps import steps_of

LEASES = {"main": timedelta(minutes=60), "research": timedelta(hours=26)}
MAX_WAIT = timedelta(minutes=30)


def research_jobs():
    return and_(Job.thumbnail_id.is_(None),
                or_(Job.study_id.is_not(None), Job.growth_analysis_id.is_not(None), Job.account_plan_id.is_not(None)))


class ClaimJob:
    def __init__(self, session: Session, lane: str = "main", loaded_tool: str | None = None):
        self.session = session
        self.lane = lane
        self.loaded_tool = loaded_tool

    def execute(self) -> Job | None:
        now = func.now()
        in_lane = research_jobs() if self.lane == "research" else not_(research_jobs())
        overdue = case((Job.created_at < now - MAX_WAIT, 0), else_=1)
        same_tool = case((Job.step.in_(steps_of(self.loaded_tool)), 0), else_=1) if self.loaded_tool else literal(0)
        job = self.session.scalars(
            select(Job)
            .where(in_lane, or_(and_(Job.state == JobState.QUEUED, Job.run_after <= now),
                                and_(Job.state == JobState.RUNNING, Job.locked_until < now)))
            .order_by(Job.urgent.desc(), overdue, same_tool, Job.id).limit(1).with_for_update(skip_locked=True)).first()
        if job is None:
            return None
        job.state = JobState.RUNNING
        job.attempts += 1
        job.locked_until = now + LEASES[self.lane]
        return job
