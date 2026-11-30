import copy
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AccountEvent, AccountEventKind, AccountPlan, PlanState
from app.services.growth.advance_account_plan import AdvanceAccountPlan
from app.services.growth.invalid_growth import InvalidGrowth


class ToggleManualMilestone:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, account_id: int, phase_index: int, position: int) -> None:
        plan = self.session.scalars(select(AccountPlan).where(
            AccountPlan.account_id == account_id, AccountPlan.state == PlanState.ACTIVE)).first()
        if plan is None:
            raise InvalidGrowth("a conta não tem plano ativo")
        if phase_index != plan.current_phase:
            raise InvalidGrowth("só os marcos da fase atual podem ser marcados")
        phases = copy.deepcopy(plan.phases)
        milestones = phases[phase_index]["milestones"]
        if not 0 <= position < len(milestones) or milestones[position]["metric"] != "manual":
            raise InvalidGrowth("esse marco é medido pelas medições, não à mão")
        milestone = milestones[position]
        if milestone["achieved_at"]:
            milestone["achieved_at"], milestone["evidence"] = None, ""
            message = f"Marco desmarcado à mão: {milestone['label']}."
        else:
            milestone["achieved_at"], milestone["evidence"] = datetime.now(UTC).isoformat(), "marcado à mão"
            message = f"Marco alcançado: {milestone['label']} (marcado à mão)."
        plan.phases = phases
        self.session.add(AccountEvent(account_id=account_id, account_plan_id=plan.id,
                                      kind=AccountEventKind.MILESTONE, message=message))
        self.session.flush()
        AdvanceAccountPlan(self.session).execute(account_id)
