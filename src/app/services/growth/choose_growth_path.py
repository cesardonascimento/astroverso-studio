from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Account, AccountPlan, GrowthAnalysis, GrowthState, PlanOrigin, PlanState
from app.services.growth.draft_account_plan import PLAN_STEP
from app.services.growth.growth_guide import LoadGrowthGuide
from app.services.growth.invalid_growth import InvalidGrowth
from app.services.jobs import EnqueueJob


@dataclass
class ChosenPath:
    plans: list[AccountPlan] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


class ChooseGrowthPath:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, instance: str, analysis_id: int, goal: str) -> ChosenPath:
        analysis = self.session.get(GrowthAnalysis, analysis_id)
        if analysis is None or analysis.state != GrowthState.DONE:
            raise InvalidGrowth("a análise não está pronta")
        path = next((item for item in analysis.paths if item["goal"] == goal), None)
        if path is None:
            raise InvalidGrowth(f"a análise não tem o caminho {goal}")
        if not path["accounts"]:
            raise InvalidGrowth("o caminho não tem nenhuma conta válida")
        chosen = ChosenPath()
        parameters = LoadGrowthGuide().execute().plan_parameters
        for proposal in path["accounts"]:
            account = self._account(proposal)
            if account is None:
                chosen.skipped.append(f"{proposal['name']}: a conta não existe mais")
                continue
            active = self._active(account)
            if active is not None and active.niche_key != proposal["niche_key"]:
                chosen.skipped.append(f"{account.name}: já segue o nicho {active.niche_name}, que não muda")
                continue
            plan = AccountPlan(account=account, version=self._next_version(account), origin=PlanOrigin.PATH,
                               state=PlanState.DRAFTING, instance=instance, growth_analysis_id=analysis.id,
                               goal=goal, country=proposal["country"], niche_key=proposal["niche_key"],
                               niche_name=proposal["niche_name"], audience=proposal["audience"],
                               editorial_line=proposal["editorial_line"], role=proposal["role"],
                               videos_per_week=proposal["videos_per_week"], strategies=proposal["strategies"],
                               model=analysis.model, effort=analysis.effort, parameters=parameters)
            self.session.add(plan)
            self.session.flush()
            EnqueueJob(self.session).execute(instance, None, PLAN_STEP, account_plan_id=plan.id)
            chosen.plans.append(plan)
        analysis.chosen_goal = goal
        analysis.chosen_at = datetime.now(UTC)
        return chosen

    def _account(self, proposal: dict) -> Account | None:
        if proposal["account_id"]:
            account = self.session.get(Account, proposal["account_id"])
            return account if account is not None and account.archived_at is None else None
        account = Account(network=proposal["network"], name=proposal["name"], handle="",
                          markets=[proposal["country"]], notes=proposal["role"], planned=True)
        self.session.add(account)
        self.session.flush()
        return account

    def _active(self, account: Account) -> AccountPlan | None:
        return self.session.scalars(select(AccountPlan).where(
            AccountPlan.account_id == account.id, AccountPlan.state == PlanState.ACTIVE)).first()

    def _next_version(self, account: Account) -> int:
        latest = self.session.scalar(select(func.max(AccountPlan.version)).where(
            AccountPlan.account_id == account.id))
        return (latest or 0) + 1
