from decimal import Decimal

from sqlalchemy.orm import Session

from app.ai.claude import ClaudeUsage
from app.models import AccountPlan, Generation, GrowthAnalysis, LlmCall, MediaItem, Study, Thumbnail


class RecordLlmCall:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, generation: Generation | None, step: str, usage: ClaudeUsage,
                study: Study | None = None, growth_analysis: GrowthAnalysis | None = None,
                account_plan: AccountPlan | None = None, media_item: MediaItem | None = None,
                thumbnail: Thumbnail | None = None) -> LlmCall:
        call = LlmCall(generation_id=generation.id if generation else None, study_id=study.id if study else None,
                       growth_analysis_id=growth_analysis.id if growth_analysis else None,
                       account_plan_id=account_plan.id if account_plan else None,
                       media_item_id=media_item.id if media_item else None,
                       thumbnail_id=thumbnail.id if thumbnail else None,
                       step=step, model=usage.model, input_tokens=usage.input_tokens,
                       output_tokens=usage.output_tokens, cache_write_tokens=usage.cache_write_tokens,
                       cache_read_tokens=usage.cache_read_tokens, batch=usage.batch, web_searches=usage.web_searches,
                       web_fetches=usage.web_fetches,
                       cost_usd=Decimal(str(usage.cost_usd)), duration_ms=usage.duration_ms, ok=usage.error is None,
                       error=usage.error)
        self.session.add(call)
        for owner in (generation, study, growth_analysis, account_plan, media_item, thumbnail):
            if owner is not None:
                owner.cost_usd = (owner.cost_usd or Decimal(0)) + call.cost_usd
        for owner in (study, growth_analysis, account_plan):
            if owner is not None:
                owner.web_searches = (owner.web_searches or 0) + usage.web_searches
        return call
