from datetime import UTC, datetime, timedelta

import pytest

from app.ai.claude import ClaudeCallFailed, ClaudeUsage, StructuredResult, WebSource
from app.config import settings
from app.models import (Account, AccountMetric, GrowthAnalysis, GrowthState, Job, LlmCall, Study, StudyItem,
                        StudyState)
from app.services.growth.growth_outputs import PathsOutput, PrecedentsOutput
from app.worker import ClaimJob, RunJob

PRECEDENTS = {"summary": "Curiosidades crescem rápido no TikTok.", "items": [
    {"category": "curiosidades", "country": "BR", "network": "tiktok", "verified": True,
     "cases": [{"who": "@fatos no TikTok", "what": "3 vídeos por dia, sem rosto", "numbers": "1 milhão de seguidores",
                "timeframe": "8 meses", "source_url": "https://example.com/caso"}],
     "benchmarks": [], "lessons": "ritmo diário"},
    {"category": "financas", "country": "BR", "network": "tiktok", "verified": True,
     "cases": [{"who": "@invente", "what": "x", "numbers": "y", "timeframe": "", "source_url": "https://x.com/z"}],
     "benchmarks": [], "lessons": ""}]}


def path(goal, account_id=0, network="tiktok", strategies=("viral", "inexistente")):
    return {"goal": goal, "title": f"Caminho {goal}", "pitch": "aposta", "time_to_monetize": "3 a 5 meses",
            "income_range": "R$ 500 a 1.500", "income_measured": True, "risks": ["conteúdo reutilizado"],
            "evidence": [{"claim": "nicho cresce", "basis": "Precedente", "reference": "https://example.com/caso"},
                         {"claim": "chute", "basis": "achismo", "reference": ""}],
            "accounts": [{"account_id": account_id, "name": "Fatos BR", "network": network, "country": "br",
                          "niche_key": "Curiosidades", "niche_name": "Curiosidades", "audience": "jovens",
                          "editorial_line": "fatos curtos", "videos_per_week": 7, "strategies": list(strategies),
                          "role": "principal"}]}


class FakeClaude:
    def __init__(self):
        self.calls = []
        self.fail_paths = False
        self.account_id = 0

    def execute(self, system, user, output, web_search=None):
        self.calls.append((system, user, output, web_search))
        usage = ClaudeUsage("claude-opus-5-5", 10000, 2000, 1000, web_searches=4 if web_search else 0)
        if output is PrecedentsOutput:
            return StructuredResult(output.model_validate(PRECEDENTS), usage,
                                    [WebSource("https://example.com/caso", "Caso")])
        if self.fail_paths:
            raise ClaudeCallFailed("fora do ar", ClaudeUsage("claude-opus-5-5", 100, 0, 5), permanent=True)
        paths = [path("renda-rapida", self.account_id), path("menos-trabalho", network="youtube"),
                 path("renda-rapida"), path("desconhecido")]
        return StructuredResult(output.model_validate({"summary": "compare", "paths": paths}), usage, [])


@pytest.fixture
def claude(monkeypatch):
    fake = FakeClaude()
    monkeypatch.setattr("app.services.growth.call_growth_research.study_generator", lambda model, effort: fake)
    return fake


def run_queue(session, database_url, tmp_path):
    instance = settings().instance_name
    while True:
        job = ClaimJob(session).execute(instance)
        session.commit()
        if job is None:
            return
        RunJob(database_url, tmp_path).execute(job.id)
        session.expire_all()


def networks_study(session, days_old=0):
    study = Study(view="networks", instance="a", state=StudyState.DONE, subjects=["tiktok"],
                  finished_at=datetime.now(UTC) - timedelta(days=days_old))
    study.items.append(StudyItem(subject="tiktok", label="TikTok", monetization_level="alto", monetization_score=70,
                                 rationale="paga", details={"verified": True, "trend": "subindo", "programs": [
                                     {"name": "Creator Rewards", "requirements": ["10 mil seguidores"],
                                      "payout": "US$ 0,40", "eligible_from_creator_country": True}]}))
    session.add(study)
    session.commit()
    return study


def account(session, followers=1200):
    item = Account(network="tiktok", name="Curiosidades", handle="curiosidades", markets=["BR"])
    item.metrics.append(AccountMetric(followers=followers, views_30d=50000))
    session.add(item)
    session.commit()
    return item


def test_form_warns_about_missing_and_stale_studies(client, session):
    networks_study(session, days_old=45)
    page = client.get("/growth/new").text
    assert "O estudo de Redes tem 45 dias." in page
    assert "Falta o estudo de Países." in page and "Falta um estudo de Assuntos." in page
    assert "Renda mais rápida" in page and "claude-opus-5-5" in page


def test_analysis_runs_in_the_queue_with_the_context(client, session, database_url, tmp_path, claude):
    study = networks_study(session)
    account(session)
    response = client.post("/growth", data={"goals": ["renda-rapida", "menos-trabalho"], "videos_per_week": "10",
                                            "web_searches": "6", "web_pages": "2", "model": "claude-sonnet-5-5",
                                            "effort": "medium"}, follow_redirects=False)
    assert response.status_code == 303
    analysis = session.query(GrowthAnalysis).one()
    assert analysis.state == GrowthState.QUEUED and session.query(Job).one().growth_analysis_id == analysis.id
    assert analysis.goals == ["renda-rapida", "menos-trabalho"]
    assert analysis.parameters == {"videos_per_week": 10, "web_searches": 6, "web_pages": 2}

    run_queue(session, database_url, tmp_path)
    session.refresh(analysis)
    assert analysis.state == GrowthState.DONE
    context = analysis.context
    assert context["studies"]["networks"]["id"] == study.id
    assert context["networks"][0]["programs"][0]["name"] == "Creator Rewards"
    assert context["accounts"][0]["followers"] == 1200
    assert {strategy["name"] for strategy in context["catalog"][0]["strategies"]} >= {"viral"}
    assert "Falta o estudo de Países." in context["warnings"]
    page = client.get("/growth").text
    assert f"Análise #{analysis.id}" in page and "Curiosidades" in page


def test_analysis_finds_precedents_and_drafts_one_path_per_goal(client, session, database_url, tmp_path, claude):
    networks_study(session)
    existing = account(session)
    claude.account_id = existing.id
    client.post("/growth", data={"goals": ["renda-rapida", "menos-trabalho"], "web_searches": "6", "web_pages": "2"})
    run_queue(session, database_url, tmp_path)
    analysis = session.query(GrowthAnalysis).one()
    assert analysis.state == GrowthState.DONE

    precedents_call, paths_call = claude.calls
    assert precedents_call[2] is PrecedentsOutput and precedents_call[3].max_uses == 6
    assert precedents_call[3].max_pages == 2 and "até 6 buscas" in precedents_call[1]
    assert "faltam estudos de Assuntos" in precedents_call[1]
    assert paths_call[2] is PathsOutput and paths_call[3] is None
    assert "Renda mais rápida" in paths_call[0] and "Menos trabalho" in paths_call[0]
    assert "Renda a longo prazo" not in paths_call[0]
    assert "até 7 vídeos por semana" in paths_call[1] and "@fatos no TikTok" in paths_call[1]

    assert analysis.precedents[0]["verified"] and not analysis.precedents[1]["verified"]
    assert [item["goal"] for item in analysis.paths] == ["renda-rapida", "menos-trabalho"]
    rapid, less = analysis.paths
    account_plan = rapid["accounts"][0]
    assert (account_plan["account_id"], account_plan["is_new"], account_plan["country"]) == (existing.id, False, "BR")
    assert account_plan["niche_key"] == "curiosidades" and account_plan["strategies"] == ["viral"]
    assert [evidence["basis"] for evidence in rapid["evidence"]] == ["precedente", "inferido"]
    assert less["accounts"] == [] and "youtube não está no catálogo" in less["dropped"][0]
    assert session.query(LlmCall).filter_by(growth_analysis_id=analysis.id).count() == 2
    assert analysis.web_searches == 4 and analysis.cost_usd > 0

    page = client.get("/growth").text
    assert "Caminho renda-rapida" in page and "Fatos BR" in page and "@fatos no TikTok" in page
    assert 'href="https://x.com/z"' in page


def test_failed_paths_keep_the_precedents_and_the_cost(client, session, database_url, tmp_path, claude):
    claude.fail_paths = True
    client.post("/growth", data={"goals": ["renda-rapida"]})
    run_queue(session, database_url, tmp_path)
    analysis = session.query(GrowthAnalysis).one()
    assert analysis.state == GrowthState.FAILED and "fora do ar" in analysis.last_error
    assert len(analysis.precedents) == 2
    assert session.query(LlmCall).filter_by(growth_analysis_id=analysis.id).count() == 2
    assert "A análise falhou" in client.get(f"/growth/{analysis.id}").text


def test_refuses_bad_input_and_a_second_analysis(client, session):
    response = client.post("/growth", data={"goals": []})
    assert response.status_code == 422 and "marque pelo menos um objetivo" in response.text
    response = client.post("/growth", data={"goals": ["renda-rapida"], "videos_per_week": "0"})
    assert response.status_code == 422 and "use um número de 1 a 100" in response.text
    client.post("/growth", data={"goals": ["renda-rapida"]})
    response = client.post("/growth", data={"goals": ["renda-rapida"]})
    assert response.status_code == 422 and "já tem uma análise em andamento" in response.text
    analysis = session.query(GrowthAnalysis).one()
    assert (analysis.model, analysis.effort) == (settings().growth_model, settings().growth_effort)
    assert analysis.parameters["web_searches"] == settings().growth_web_searches
