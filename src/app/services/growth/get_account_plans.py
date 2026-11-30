from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AccountPlan, PlanState


@dataclass
class AccountPlans:
    active: AccountPlan | None
    drafting: AccountPlan | None
    failed: AccountPlan | None
    history: list[AccountPlan]


class GetAccountPlans:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, account_id: int) -> AccountPlans:
        plans = list(self.session.scalars(select(AccountPlan).where(AccountPlan.account_id == account_id)
                                          .order_by(AccountPlan.version.desc())))
        latest = plans[0] if plans else None
        return AccountPlans(
            active=next((plan for plan in plans if plan.state == PlanState.ACTIVE), None),
            drafting=next((plan for plan in plans if plan.state == PlanState.DRAFTING), None),
            failed=latest if latest is not None and latest.state == PlanState.FAILED else None,
            history=plans)
