from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai.claude import ClaudeCallFailed, StructuredResult, WebSearch
from app.dependencies import study_generator
from app.models import GrowthAnalysis
from app.services.costs import RecordLlmCall


class CallGrowthResearch:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, analysis: GrowthAnalysis, step: str, system: str, user: str, output: type[BaseModel],
                web: WebSearch | None = None) -> StructuredResult:
        try:
            result = study_generator(analysis.model, analysis.effort).execute(system, user, output, web)
        except ClaudeCallFailed as error:
            RecordLlmCall(self.session).execute(None, step, error.usage, growth_analysis=analysis)
            raise
        RecordLlmCall(self.session).execute(None, step, result.usage, growth_analysis=analysis)
        analysis.web_fetches = (analysis.web_fetches or 0) + result.usage.web_fetches
        return result
