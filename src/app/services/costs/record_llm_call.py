from decimal import Decimal

from sqlalchemy.orm import Session

from app.ai.claude import ClaudeUsage
from app.models import Generation, LlmCall, Study


class RecordLlmCall:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, generation: Generation | None, step: str, usage: ClaudeUsage,
                study: Study | None = None) -> LlmCall:
        call = LlmCall(generation_id=generation.id if generation else None, study_id=study.id if study else None,
                       step=step, model=usage.model, input_tokens=usage.input_tokens,
                       output_tokens=usage.output_tokens, web_searches=usage.web_searches,
                       web_fetches=usage.web_fetches,
                       cost_usd=Decimal(str(usage.cost_usd)), duration_ms=usage.duration_ms, ok=usage.error is None,
                       error=usage.error)
        self.session.add(call)
        for owner in (generation, study):
            if owner is not None:
                owner.cost_usd = (owner.cost_usd or Decimal(0)) + call.cost_usd
        if study is not None:
            study.web_searches = (study.web_searches or 0) + usage.web_searches
        return call
