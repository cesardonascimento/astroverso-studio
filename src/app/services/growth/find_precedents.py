import json

from sqlalchemy.orm import Session

from app.ai.claude import WebSearch
from app.config import CONTENT_DIR
from app.lib.content import ReadMarkdown
from app.services.studies import LoadMoneyFirst
from app.models import GrowthAnalysis
from app.services.growth.call_growth_research import CallGrowthResearch
from app.services.growth.describe_preferences import DescribePreferences
from app.services.growth.growth_outputs import PrecedentsOutput

PRECEDENTS_STEP = "growth.precedents"


class FindPrecedents:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, analysis: GrowthAnalysis) -> str:
        system = "\n\n".join([ReadMarkdown().execute(CONTENT_DIR / "growth" / "precedents.md").body,
                               LoadMoneyFirst().execute()])
        preferences = DescribePreferences().execute(analysis.preferences)
        searches = analysis.parameters.get("web_searches", 1)
        pages = analysis.parameters.get("web_pages", 0)
        result = CallGrowthResearch(self.session).execute(
            analysis, PRECEDENTS_STEP, system, self._request(analysis.context, searches, pages) + preferences,
            PrecedentsOutput,
            WebSearch(searches, country=analysis.context["creator_country"]["code"], max_pages=pages))
        urls = {source.url for source in result.sources}
        analysis.precedents = [{**item.model_dump(), "verified": item.verified and self._has_source(item, urls)}
                               for item in result.value.items]
        analysis.sources = [{"url": source.url, "title": source.title} for source in result.sources]
        analysis.context = {**analysis.context, "precedents_summary": result.value.summary}
        analysis.prompt_text = system
        return f"{len(analysis.precedents)} combinações pesquisadas"

    def _request(self, context: dict, searches: int, pages: int) -> str:
        budget = f"Você tem até {searches} buscas na web" + (f" e pode ler até {pages} páginas inteiras." if pages
                                                              else ".")
        lines = [f"Data de hoje: {context['date']}.",
                 f"O criador mora em: {context['creator_country']['name']} ({context['creator_country']['code']}).",
                 budget]
        combinations = context.get("combinations") or []
        if combinations:
            lines.append("Pesquise estas combinações (categoria | país | rede), na ordem, e devolva cada uma com os "
                         "identificadores exatos:")
            lines += [f"- {item['category']} | {item['country']} | {item['network']}: {item['category_name']}, "
                      f"nota {item['score']}/100" for item in combinations]
        else:
            lines.append("Ainda não há combinações calculadas (faltam estudos de Assuntos). Escolha até 5 combinações "
                         "de nicho, país e rede promissoras a partir dos dados abaixo e pesquise essas.")
        lines.append("Dados das redes (programas e requisitos) e das contas do criador:")
        lines.append(json.dumps({"networks": context.get("networks", []), "accounts": context.get("accounts", []),
                                 "categories": context.get("categories", [])}, ensure_ascii=False))
        return "\n".join(lines)

    def _has_source(self, item, urls: set[str]) -> bool:
        cited = [case.source_url for case in item.cases] + [benchmark.source_url for benchmark in item.benchmarks]
        return any(url in urls for url in cited)
