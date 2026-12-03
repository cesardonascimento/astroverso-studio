import json
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.claude import WebSearch
from app.config import CONTENT_DIR
from app.services.settings import studio_settings
from app.lib.content import ReadMarkdown
from app.models import AccountEvent, AccountPlan, GrowthAnalysis, PlanOrigin, PlanState, StudyView
from app.services.catalog import ListStrategies
from app.services.growth.call_growth_research import CallGrowthResearch
from app.services.growth.describe_preferences import DescribePreferences
from app.services.growth.advance_account_plan import AdvanceAccountPlan
from app.services.growth.plan_outputs import MilestoneOutput, PhaseOutput, PlanOutput
from app.services.studies import CurrentStudy, LoadMoneyFirst

PLAN_STEP = "growth.plan"
METRICS = {"followers", "views_30d", "manual"}
BASES = {"oficial", "precedente", "estudo", "inferido"}


class DraftAccountPlan:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, plan: AccountPlan) -> str:
        documents = ["plan.md"] + (["revise.md"] if plan.origin == PlanOrigin.REVISION else [])
        texts = [ReadMarkdown().execute(CONTENT_DIR / "growth" / name).body for name in documents]
        system = "\n\n".join([texts[0], LoadMoneyFirst().execute(), *texts[1:]])
        searches = plan.parameters.get("web_searches", 1)
        pages = plan.parameters.get("web_pages", 0)
        result = CallGrowthResearch(self.session).execute(
            plan, PLAN_STEP, system, self._request(plan, searches, pages), PlanOutput,
            WebSearch(searches, country=plan.country, max_pages=pages))
        strategies = {strategy.name for strategy in ListStrategies().execute(plan.account.network)}
        phases = [self._phase(phase, strategies) for phase in result.value.phases]
        if not phases:
            raise ValueError("o Claude não devolveu nenhuma fase")
        now = datetime.now(UTC)
        for previous in self.session.scalars(select(AccountPlan).where(
                AccountPlan.account_id == plan.account_id, AccountPlan.state == PlanState.ACTIVE,
                AccountPlan.id != plan.id)):
            previous.state = PlanState.SUPERSEDED
        plan.phases = phases
        plan.current_phase = max(0, min(result.value.current_phase, len(phases) - 1))
        plan.phase_started_at = now
        plan.summary = result.value.summary
        plan.sources = [{"url": source.url, "title": source.title} for source in result.sources]
        plan.prompt_text = system
        plan.state = PlanState.ACTIVE
        plan.last_error = None
        plan.finished_at = now
        self.session.flush()
        AdvanceAccountPlan(self.session).execute(plan.account_id)
        return f"{len(phases)} fases"

    def _phase(self, phase: PhaseOutput, strategies: set[str]) -> dict:
        milestones = phase.milestones or [MilestoneOutput(label="fase concluída", metric="manual", target=0,
                                                          basis="inferido", source_url="")]
        return {**phase.model_dump(exclude={"milestones", "strategies"}),
                "videos_per_week": max(1, phase.videos_per_week), "expected_weeks": max(1, phase.expected_weeks),
                "strategies": [name for name in phase.strategies if name in strategies],
                "milestones": [{**milestone.model_dump(),
                                "metric": milestone.metric if milestone.metric in METRICS else "manual",
                                "basis": milestone.basis.strip().lower()
                                if milestone.basis.strip().lower() in BASES else "inferido",
                                "achieved_at": None, "evidence": ""}
                               for milestone in milestones]}

    def _request(self, plan: AccountPlan, searches: int, pages: int) -> str:
        account = plan.account
        budget = f"Você tem até {searches} buscas na web" + (f" e pode ler até {pages} páginas inteiras." if pages
                                                              else ".")
        data = {
            "account": {"name": account.name, "network": account.network, "handle": account.handle,
                        "new": account.planned,
                        "measurements": [{"date": metric.measured_at.date().isoformat(),
                                          "followers": metric.followers, "views_30d": metric.views_30d}
                                         for metric in account.metrics[:12]]},
            "editorial": {"country": plan.country, "niche": plan.niche_name, "audience": plan.audience,
                          "editorial_line": plan.editorial_line, "role": plan.role,
                          "videos_per_week": plan.videos_per_week, "strategies": plan.strategies},
            "network_study": self._network(account.network),
            "posting_from_creator_country": self._posting(plan.country, account.network),
            "catalog": [{"name": strategy.name, "description": strategy.description}
                        for strategy in ListStrategies().execute(account.network)],
            "precedents": self._precedents(plan),
        }
        lines = [f"Data de hoje: {datetime.now(UTC).date().isoformat()}.",
                 f"O criador mora em: {studio_settings().creator_country}.", budget,
                 "## Conta e linha editorial", json.dumps(data, ensure_ascii=False)]
        analysis = self.session.get(GrowthAnalysis, plan.growth_analysis_id) if plan.growth_analysis_id else None
        if analysis is not None and analysis.preferences:
            lines.append(DescribePreferences().execute(analysis.preferences).strip())
        if plan.origin == PlanOrigin.REVISION:
            lines += ["## Plano atual e progresso", json.dumps(self._previous(plan), ensure_ascii=False),
                      "## Pedido do criador", plan.request or "(nenhum: revise pelo progresso)"]
        return "\n".join(lines)

    def _network(self, network: str) -> dict | None:
        study = CurrentStudy(self.session).execute(StudyView.NETWORKS)
        item = next((item for item in study.items if item.subject == network), None) if study else None
        if item is None:
            return None
        return {"study": study.id, "score": item.monetization_score, "programs": item.details.get("programs", []),
                "trend": item.details.get("trend", "")}

    def _posting(self, country: str, network: str) -> dict | None:
        study = CurrentStudy(self.session).execute(StudyView.COUNTRIES)
        item = next((item for item in study.items if item.subject == country), None) if study else None
        return (item.details.get("posting") or {}).get(network) if item else None

    def _precedents(self, plan: AccountPlan) -> list[dict]:
        analysis = self.session.get(GrowthAnalysis, plan.growth_analysis_id) if plan.growth_analysis_id else None
        if analysis is None:
            return []
        same = [item for item in analysis.precedents
                if item["category"] == plan.niche_key or item["network"] == plan.account.network]
        return same or analysis.precedents

    def _previous(self, plan: AccountPlan) -> dict:
        previous = self.session.scalars(select(AccountPlan).where(
            AccountPlan.account_id == plan.account_id, AccountPlan.state == PlanState.ACTIVE,
            AccountPlan.id != plan.id)).first()
        if previous is None:
            return {}
        events = self.session.scalars(select(AccountEvent).where(AccountEvent.account_id == plan.account_id)
                                      .order_by(AccountEvent.id.desc()).limit(30))
        return {"version": previous.version, "summary": previous.summary, "phases": previous.phases,
                "current_phase": previous.current_phase,
                "phase_started_at": previous.phase_started_at.isoformat() if previous.phase_started_at else None,
                "events": [{"date": event.created_at.date().isoformat(), "message": event.message}
                           for event in events]}
