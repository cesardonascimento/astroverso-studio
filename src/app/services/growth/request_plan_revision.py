from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.services.settings import studio_settings
from app.models import AccountPlan, PlanOrigin, PlanState
from app.services.growth.draft_account_plan import PLAN_STEP
from app.services.growth.growth_guide import LoadGrowthGuide
from app.services.growth.invalid_growth import InvalidGrowth
from app.services.jobs import EnqueueJob


class RequestPlanRevision:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, instance: str, account_id: int, request: str) -> AccountPlan:
        plans = list(self.session.scalars(select(AccountPlan).where(AccountPlan.account_id == account_id)))
        active = next((plan for plan in plans if plan.state == PlanState.ACTIVE), None)
        if active is None:
            raise InvalidGrowth("a conta não tem plano ativo para revisar")
        if any(plan.state == PlanState.DRAFTING for plan in plans):
            raise InvalidGrowth("já tem uma versão do plano sendo montada")
        config = studio_settings()
        version = self.session.scalar(select(func.max(AccountPlan.version)).where(
            AccountPlan.account_id == account_id)) + 1
        plan = AccountPlan(
            account_id=account_id, version=version, origin=PlanOrigin.REVISION, state=PlanState.DRAFTING,
            instance=instance, growth_analysis_id=active.growth_analysis_id, goal=active.goal, country=active.country,
            niche_key=active.niche_key, niche_name=active.niche_name, audience=active.audience,
            editorial_line=active.editorial_line, role=active.role, videos_per_week=active.videos_per_week,
            strategies=active.strategies, request=request.strip(), model=config.growth_model,
            effort=config.growth_effort, parameters=LoadGrowthGuide().execute().plan_parameters)
        self.session.add(plan)
        self.session.flush()
        EnqueueJob(self.session).execute(instance, None, PLAN_STEP, account_plan_id=plan.id)
        return plan
