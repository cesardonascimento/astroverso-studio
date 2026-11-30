import json

from sqlalchemy.orm import Session

from app.config import CONTENT_DIR
from app.lib.content import ReadMarkdown
from app.lib.countries import ListCountries
from app.models import GrowthAnalysis
from app.services.categories import category_slug
from app.services.growth.call_growth_research import CallGrowthResearch
from app.services.growth.growth_goals import ListGrowthGoals
from app.services.growth.growth_outputs import PathAccountOutput, PathOutput, PathsOutput

PATHS_STEP = "growth.paths"
BASES = {"estudo", "precedente", "inferido"}


class DraftPaths:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, analysis: GrowthAnalysis) -> str:
        goals = [goal for goal in ListGrowthGoals().execute() if goal.key in analysis.goals]
        system = "\n\n".join([ReadMarkdown().execute(CONTENT_DIR / "growth" / "paths.md").body, "## Objetivos",
                              *[f"### {goal.name} (`{goal.key}`)\n{goal.text}" for goal in goals]])
        result = CallGrowthResearch(self.session).execute(analysis, PATHS_STEP, system, self._request(analysis),
                                                          PathsOutput)
        paths = {}
        for path in result.value.paths:
            if path.goal in analysis.goals and path.goal not in paths:
                paths[path.goal] = self._path(path, analysis.context)
        analysis.paths = [paths[goal] for goal in analysis.goals if goal in paths]
        analysis.summary = result.value.summary
        analysis.prompt_text = "\n\n---\n\n".join(text for text in [analysis.prompt_text, system] if text)
        return f"{len(analysis.paths)} caminhos"

    def _request(self, analysis: GrowthAnalysis) -> str:
        context = {key: value for key, value in analysis.context.items() if key != "precedents_summary"}
        return "\n".join([
            f"Objetivos pedidos, um caminho para cada: {', '.join(analysis.goals)}.",
            f"O criador consegue publicar até {analysis.parameters.get('videos_per_week')} vídeos por semana, somando "
            "todas as contas.",
            "## Dados do studio", json.dumps(context, ensure_ascii=False),
            "## Precedentes pesquisados", analysis.context.get("precedents_summary", ""),
            json.dumps(analysis.precedents, ensure_ascii=False)])

    def _path(self, path: PathOutput, context: dict) -> dict:
        accounts, dropped = [], []
        for account in path.accounts:
            problem = self._problem(account, context)
            if problem:
                dropped.append(f"{account.name}: {problem}")
            else:
                accounts.append(self._account(account, context))
        return {**path.model_dump(exclude={"accounts", "evidence"}), "key": path.goal, "accounts": accounts,
                "dropped": dropped,
                "evidence": [{**evidence.model_dump(), "basis": evidence.basis.strip().lower()
                              if evidence.basis.strip().lower() in BASES else "inferido"}
                             for evidence in path.evidence]}

    def _problem(self, account: PathAccountOutput, context: dict) -> str:
        networks = {network["network"] for network in context.get("catalog", [])}
        if account.network not in networks:
            return f"a rede {account.network} não está no catálogo do studio"
        if account.country.upper() not in {country.code for country in ListCountries().execute()}:
            return f"país desconhecido: {account.country}"
        existing = {item["id"]: item for item in context.get("accounts", [])}
        if account.account_id and account.account_id not in existing:
            return f"conta {account.account_id} não existe"
        if account.account_id and existing[account.account_id]["network"] != account.network:
            return "a conta é de outra rede"
        country = next((item for item in context.get("countries", []) if item["code"] == account.country.upper()),
                       None)
        posting = ((country or {}).get("posting_from_creator_country") or {}).get(account.network)
        if posting and "não" in (posting["reach"], posting["monetization"]):
            return (f"postando de {context['creator_country']['code']}, a conta não alcança ou não ganha com o "
                    f"público de {account.country.upper()} nessa rede")
        return ""

    def _account(self, account: PathAccountOutput, context: dict) -> dict:
        catalog = next(network for network in context["catalog"] if network["network"] == account.network)
        known = {strategy["name"] for strategy in catalog["strategies"]}
        return {**account.model_dump(), "country": account.country.upper(),
                "niche_key": category_slug(account.niche_key or account.niche_name),
                "videos_per_week": max(1, account.videos_per_week),
                "strategies": [name for name in account.strategies if name in known],
                "is_new": not account.account_id}
