from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AccountEvent, AccountMetric, AccountPlan


@dataclass
class PlanProgress:
    deadline: datetime | None = None
    days_left: int | None = None
    off_track: bool = False
    completed: bool = False
    values: dict[str, int | None] = field(default_factory=dict)
    events: list[AccountEvent] = field(default_factory=list)


class DescribePlanProgress:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, plan: AccountPlan | None) -> PlanProgress:
        if plan is None or not plan.phases:
            return PlanProgress()
        phase = plan.phases[plan.current_phase]
        completed = bool(phase.get("completed_at"))
        metric = self.session.scalars(select(AccountMetric).where(AccountMetric.account_id == plan.account_id)
                                      .order_by(AccountMetric.measured_at.desc(), AccountMetric.id.desc())).first()
        events = list(self.session.scalars(select(AccountEvent).where(AccountEvent.account_id == plan.account_id)
                                           .order_by(AccountEvent.id.desc()).limit(50)))
        progress = PlanProgress(completed=completed, events=events,
                                values={"followers": metric.followers if metric else None,
                                        "views_30d": metric.views_30d if metric else None})
        if plan.phase_started_at is None or completed:
            return progress
        progress.deadline = plan.phase_started_at + timedelta(weeks=phase["expected_weeks"])
        progress.days_left = (progress.deadline - datetime.now(UTC)).days
        progress.off_track = datetime.now(UTC) > progress.deadline
        return progress
