from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai.claude import ClaudeCallFailed, ClaudeUsage, StructuredResult, WebSearch
from app.dependencies import study_generator
from app.models import AccountPlan, GrowthAnalysis, PlanOrigin
from app.services.settings import studio_settings
from app.services.costs import RecordLlmCall


class CallGrowthResearch:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, owner: GrowthAnalysis | AccountPlan, step: str, system: str, user: str,
                output: type[BaseModel], web: WebSearch | None = None) -> StructuredResult:
        try:
            result = study_generator(owner.model, owner.effort, self._batch(owner)).execute(system, user, output, web)
        except ClaudeCallFailed as error:
            self._record(owner, step, error.usage)
            raise
        self._record(owner, step, result.usage)
        owner.web_fetches = (owner.web_fetches or 0) + result.usage.web_fetches
        return result

    def _batch(self, owner: GrowthAnalysis | AccountPlan) -> bool:
        choice = studio_settings().research_batch
        revision = isinstance(owner, AccountPlan) and owner.origin == PlanOrigin.REVISION
        return choice == "all" or (choice == "studies" and revision)

    def _record(self, owner: GrowthAnalysis | AccountPlan, step: str, usage: ClaudeUsage) -> None:
        if isinstance(owner, AccountPlan):
            RecordLlmCall(self.session).execute(None, step, usage, account_plan=owner)
        else:
            RecordLlmCall(self.session).execute(None, step, usage, growth_analysis=owner)
