import json
import re
from datetime import date, datetime, timezone

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai.claude import WebSearch
from app.config import CONTENT_DIR
from app.dependencies import study_generator
from app.lib.content import ReadMarkdown
from app.models import Account
from app.services.accounts import GetAccount
from app.services.catalog import ListThumbnailFonts, ListThumbnailStyles
from app.services.costs import RecordLlmCall
from app.services.settings import studio_settings
from app.services.thumbnails.channel_style import SUGGESTION_KEY, SuggestionState

COLOR = re.compile(r"#[0-9A-Fa-f]{6}")
COST_STEP = "thumbnails.style"
COLOR_FIELDS = ("text_color", "highlight_color", "accent_color")


class StylePrecedent(BaseModel):
    channel: str
    url: str
    observation: str


class StyleSuggestion(BaseModel):
    style: str
    font: str
    text_color: str
    highlight_color: str
    accent_color: str
    notes: str
    reasoning: str
    evidence: str
    precedents: list[StylePrecedent]


class SuggestChannelStyle:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, account_id: int) -> str:
        account = GetAccount(self.session).execute(account_id)
        config = studio_settings()
        system = ReadMarkdown().execute(CONTENT_DIR / "thumbnails" / "suggest_style.md").body
        country = (account.markets or [config.creator_country])[0]
        result = study_generator(config.study_model, "medium").execute(
            system, self._request(account, config.study_web_searches), StyleSuggestion,
            WebSearch(config.study_web_searches, country=country))
        RecordLlmCall(self.session).execute(None, COST_STEP, result.usage)
        urls = {source.url for source in result.sources}
        value = result.value
        styles = {style.id for style in ListThumbnailStyles().execute()}
        fonts = {font.name for font in ListThumbnailFonts().execute()}
        precedents = [{**item.model_dump(), "verified": item.url in urls} for item in value.precedents]
        colors = {field: getattr(value, field) if COLOR.fullmatch(getattr(value, field)) else ""
                  for field in COLOR_FIELDS}
        suggestion = {
            "state": SuggestionState.DONE, "created_at": datetime.now(timezone.utc).isoformat(),
            "style": value.style if value.style in styles else "", "font": value.font if value.font in fonts else "",
            **colors,
            "notes": value.notes.strip(), "reasoning": value.reasoning.strip(),
            "evidence": "pesquisado" if any(item["verified"] for item in precedents) else "inferido",
            "precedents": precedents, "sources": [{"url": source.url, "title": source.title}
                                                  for source in result.sources],
            "cost_usd": round(result.usage.cost_usd, 4)}
        account.thumbnail_style = {**(account.thumbnail_style or {}), SUGGESTION_KEY: suggestion}
        return f"sugestão de estilo pronta ({len(precedents)} precedente(s))"

    def _request(self, account: Account, searches: int) -> str:
        plan = account.plans[0] if account.plans else None
        channel = {"rede": account.network, "nome": account.name, "handle": account.handle,
                   "mercados": account.markets, "notas da conta": account.notes}
        if plan is not None:
            channel.update({"nicho": plan.niche_name, "público": plan.audience, "linha editorial": plan.editorial_line})
        current = {key: value for key, value in (account.thumbnail_style or {}).items()
                   if key in ("style", "font", "text_color", "highlight_color", "accent_color", "notes")}
        styles = [{"id": style.id, "título": style.title, "descrição": style.description,
                   "composição": style.composition} for style in ListThumbnailStyles().execute()]
        fonts = [font.name for font in ListThumbnailFonts().execute()]
        return "\n\n".join([
            f"Data de hoje: {date.today().isoformat()}. Você tem até {searches} buscas na web.",
            f"CANAL:\n{json.dumps(channel, ensure_ascii=False)}",
            f"IDENTIDADE ATUAL DAS THUMBS:\n{json.dumps(current, ensure_ascii=False) if current else '(nenhuma)'}",
            f"MODELOS DE ESTILO DISPONÍVEIS:\n{json.dumps(styles, ensure_ascii=False)}",
            f"FONTES DISPONÍVEIS: {', '.join(fonts)}"])
