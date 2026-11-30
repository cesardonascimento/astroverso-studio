import copy
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import AccountEvent, AccountEventKind, AccountMetric, AccountPlan, PlanState

METRIC_NAMES = {"followers": "seguidores", "views_30d": "views em 30 dias"}


def _thousands(value: int) -> str:
    return f"{value:,}".replace(",", ".")


class AdvanceAccountPlan:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, account_id: int) -> list[AccountEvent]:
        plan = self.session.scalars(select(AccountPlan).where(
            AccountPlan.account_id == account_id, AccountPlan.state == PlanState.ACTIVE)).first()
        if plan is None or not plan.phases:
            return []
        metric = self.session.scalars(select(AccountMetric).where(AccountMetric.account_id == account_id)
                                      .order_by(AccountMetric.measured_at.desc(), AccountMetric.id.desc())).first()
        phases = copy.deepcopy(plan.phases)
        events = []
        while True:
            phase = phases[plan.current_phase]
            events += self._mark(plan, phase, metric)
            if not all(milestone["achieved_at"] for milestone in phase["milestones"]):
                break
            if plan.current_phase == len(phases) - 1:
                if not phase.get("completed_at"):
                    phase["completed_at"] = datetime.now(UTC).isoformat()
                    events.append(self._event(plan, AccountEventKind.COMPLETED,
                                              f"Plano v{plan.version} concluído: todos os marcos da última fase."))
                break
            phase["completed_at"] = datetime.now(UTC).isoformat()
            plan.current_phase += 1
            plan.phase_started_at = datetime.now(UTC)
            events.append(self._event(plan, AccountEventKind.PHASE,
                                      f"Fase {phase['name']} concluída; começa a fase "
                                      f"{phases[plan.current_phase]['name']}."))
        plan.phases = phases
        for event in events:
            self.session.add(event)
        return events

    def _mark(self, plan: AccountPlan, phase: dict, metric: AccountMetric | None) -> list[AccountEvent]:
        if metric is None:
            return []
        events = []
        for milestone in phase["milestones"]:
            value = getattr(metric, milestone["metric"], None) if milestone["metric"] in METRIC_NAMES else None
            if milestone["achieved_at"] or value is None or value < milestone["target"]:
                continue
            day = metric.measured_at.astimezone(ZoneInfo(settings().tz)).strftime("%d/%m/%Y")
            milestone["achieved_at"] = metric.measured_at.isoformat()
            milestone["evidence"] = f"{_thousands(value)} {METRIC_NAMES[milestone['metric']]} na medição de {day}"
            events.append(self._event(plan, AccountEventKind.MILESTONE,
                                      f"Marco alcançado: {milestone['label']} ({milestone['evidence']})."))
        return events

    def _event(self, plan: AccountPlan, kind: str, message: str) -> AccountEvent:
        return AccountEvent(account_id=plan.account_id, account_plan_id=plan.id, kind=kind, message=message)
