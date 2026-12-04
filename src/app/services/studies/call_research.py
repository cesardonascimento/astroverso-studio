from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai.claude import ClaudeCallFailed, StructuredResult, WebSearch
from app.dependencies import study_generator
from app.services.settings import studio_settings
from app.models import Study
from app.services.costs import RecordLlmCall


class CallResearch:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, study: Study, step: str, system: str, user: str, output: type[BaseModel],
                web: WebSearch | None) -> StructuredResult:
        try:
            batch = studio_settings().research_batch != "off"
            result = study_generator(study.model, study.effort, batch).execute(system, user, output, web)
        except ClaudeCallFailed as error:
            RecordLlmCall(self.session).execute(None, step, error.usage, study)
            raise
        RecordLlmCall(self.session).execute(None, step, result.usage, study)
        study.web_fetches = (study.web_fetches or 0) + result.usage.web_fetches
        return result
