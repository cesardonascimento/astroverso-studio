from datetime import UTC, datetime, timedelta

import pytest

from app.ai.claude import ClaudeCallFailed, ClaudeUsage, StructuredResult, WebSource
from app.config import settings
from app.services.settings import studio_settings
from app.models import (Account, Category, AccountMetric, AccountPlan, GrowthAnalysis, GrowthState, Job, LlmCall, PlanState,
                        Study, StudyItem, StudyState)
from app.services.growth.growth_outputs import PathOutput, PathsOutput, PrecedentsOutput
from app.services.growth.plan_outputs import PlanOutput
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
            "income_range": "R$ 500 a 1.500", "payback": "8 a 12 meses", "income_measured": True,
            "risks": ["conteúdo reutilizado"],
            "evidence": [{"claim": "nicho cresce", "basis": "Precedente", "reference": "https://example.com/caso"},
                         {"claim": "chute", "basis": "achismo", "reference": ""}],
            "accounts": [{"account_id": account_id, "name": "Fatos BR", "network": network, "country": "br",
                          "niche_key": "Curiosidades", "niche_name": "Curiosidades", "audience": "jovens",
                          "editorial_line": "fatos curtos", "videos_per_week": 7, "strategies": list(strategies),
                          "role": "principal"}]}


def milestone(label, metric, target, basis="oficial"):
    return {"label": label, "metric": metric, "target": target, "basis": basis,
            "source_url": "https://example.com/rede" if basis == "oficial" else ""}


def phase(name, weeks, milestones, strategies=("viral",)):
    return {"name": name, "focus": f"foco {name}", "content_focus": f"conteúdo {name}", "videos_per_week": 7,
            "expected_weeks": weeks, "strategies": list(strategies), "milestones": milestones,
            "checkpoint": f"se atrasar {name}, mude o gancho"}


PLAN = {"summary": "Três fases até o Creator Rewards.", "current_phase": 9, "phases": [
    phase("Arranque", 4, [milestone("1.000 seguidores", "followers", 1000, "precedente")]),
    phase("Qualificação", 8, [milestone("10 mil seguidores", "followers", 10000),
                              milestone("100 mil views em 30 dias", "views_30d", 100000),
                              milestone("18 anos e conta comercial", "idade", 0, "chute")],
          strategies=("viral", "inexistente")),
    phase("Monetização", 12, [milestone("entrar no programa", "manual", 0)])]}


class FakeClaude:
    def __init__(self):
        self.calls = []
        self.fail_paths = False
        self.account_id = 0
        self.revised_title = ""

    def execute(self, system, user, output, web_search=None):
        self.calls.append((system, user, output, web_search))
        usage = ClaudeUsage("claude-opus-5-5", 10000, 2000, 1000, web_searches=4 if web_search else 0)
        if output is PrecedentsOutput:
            return StructuredResult(output.model_validate(PRECEDENTS), usage,
                                    [WebSource("https://example.com/caso", "Caso")])
        if output is PlanOutput:
            return StructuredResult(output.model_validate(PLAN), usage, [WebSource("https://example.com/rede", "Rede")])
        if self.fail_paths:
            raise ClaudeCallFailed("fora do ar", ClaudeUsage("claude-opus-5-5", 100, 0, 5), permanent=True)
        if output is PathOutput:
            return StructuredResult(output.model_validate({**path("menos-trabalho"), "title": self.revised_title}),
                                    usage, [])
        paths = [path("renda-rapida", self.account_id), path("menos-trabalho", network="orkut"),
                 path("renda-rapida"), path("desconhecido")]
        return StructuredResult(output.model_validate({"summary": "compare", "paths": paths}), usage, [])


@pytest.fixture
def claude(monkeypatch):
    fake = FakeClaude()
    monkeypatch.setattr("app.services.growth.call_growth_research.study_generator", lambda model, effort, batch=False: fake)
    return fake


def run_queue(session, database_url, tmp_path):
    while True:
        job = ClaimJob(session, "research").execute()
        session.commit()
        if job is None:
            return
        RunJob(database_url, tmp_path).execute(job.id)
        session.expire_all()


def networks_study(session, days_old=0):
    study = Study(view="networks", state=StudyState.DONE, subjects=["tiktok"],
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
    sports = Category(slug="esportes", name="Esportes")
    session.add(sports)
    session.flush()
    session.add(Category(slug="futebol", name="Futebol", parent_id=sports.id))
    session.flush()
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
    tiktok = next(network for network in context["catalog"] if network["network"] == "tiktok")
    assert {strategy["name"] for strategy in tiktok["strategies"]} >= {"viral"}
    assert "Falta o estudo de Países." in context["warnings"]
    assert context["categories"] == [{"key": "futebol", "name": "Futebol", "group": "Esportes"}]
    page = client.get("/growth").text
    assert f'href="/growth/{analysis.id}"' in page and "Visualizar" in page and "Curiosidades" not in page
    assert "Curiosidades" in client.get(f"/growth/{analysis.id}").text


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
    assert less["accounts"] == [] and "orkut não está no catálogo" in less["dropped"][0]
    assert session.query(LlmCall).filter_by(growth_analysis_id=analysis.id).count() == 2
    assert analysis.web_searches == 4 and analysis.cost_usd > 0

    page = client.get(f"/growth/{analysis.id}").text
    assert "Caminho renda-rapida" in page and "Fatos BR" in page and "@fatos no TikTok" in page
    assert 'href="https://x.com/z"' in page and "Se paga em" in page and "8 a 12 meses" in page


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
    assert (analysis.model, analysis.effort) == (studio_settings().growth_model, studio_settings().growth_effort)
    assert analysis.parameters["web_searches"] == studio_settings().growth_web_searches


def analysis_with_path(client, session, database_url, tmp_path, claude, account_id=0):
    networks_study(session)
    claude.account_id = account_id
    client.post("/growth", data={"goals": ["renda-rapida"]})
    run_queue(session, database_url, tmp_path)
    return session.query(GrowthAnalysis).one()


def test_choosing_a_path_creates_planned_accounts_and_drafts_their_plans(client, session, database_url, tmp_path,
                                                                         claude):
    analysis = analysis_with_path(client, session, database_url, tmp_path, claude)
    response = client.post(f"/growth/{analysis.id}/choose", data={"goal": "renda-rapida"}, follow_redirects=False)
    assert response.status_code == 303 and response.headers["location"] == "/accounts"
    account = session.query(Account).one()
    assert (account.name, account.network, account.markets, account.planned) == ("Fatos BR", "tiktok", ["BR"], True)
    plan = session.query(AccountPlan).one()
    assert (plan.state, plan.version, plan.origin, plan.niche_key) == (PlanState.DRAFTING, 1, "path", "curiosidades")
    assert plan.parameters == {"web_searches": 5, "web_pages": 2} and plan.model == analysis.model
    assert "sendo montado" in client.get(f"/accounts/{account.id}").text

    run_queue(session, database_url, tmp_path)
    session.refresh(plan)
    assert plan.state == PlanState.ACTIVE and plan.current_phase == 2 and plan.phase_started_at is not None
    assert [phase["name"] for phase in plan.phases] == ["Arranque", "Qualificação", "Monetização"]
    qualification = plan.phases[1]
    assert qualification["strategies"] == ["viral"]
    assert [(item["metric"], item["basis"]) for item in qualification["milestones"]] == [
        ("followers", "oficial"), ("views_30d", "oficial"), ("manual", "inferido")]
    system, user, output, web_search = claude.calls[-1]
    assert output is PlanOutput and web_search.max_uses == 5 and web_search.country == "BR"
    assert "Creator Rewards" in user and "@fatos no TikTok" in user and "fatos curtos" in user
    assert session.query(LlmCall).filter_by(account_plan_id=plan.id).count() == 1 and plan.cost_usd > 0
    page = client.get(f"/accounts/{account.id}").text
    assert "Plano de crescimento" in page and "Curiosidades" in page and "Conta planejada" in page
    assert "Escolhido em" in client.get(f"/growth/{analysis.id}").text

    client.post(f"/accounts/{account.id}", data={"network": "tiktok", "name": "Fatos BR", "handle": "@fatosbr",
                                                 "markets": ["BR"]})
    session.refresh(account)
    assert account.planned is False


def test_an_existing_account_keeps_its_niche(client, session, database_url, tmp_path, claude):
    existing = account(session)
    session.add(AccountPlan(account_id=existing.id, version=1, origin="manual", state=PlanState.ACTIVE, 
                            country="BR", niche_key="financas", niche_name="Finanças"))
    session.commit()
    analysis = analysis_with_path(client, session, database_url, tmp_path, claude, existing.id)
    client.post(f"/growth/{analysis.id}/choose", data={"goal": "renda-rapida"})
    assert session.query(AccountPlan).count() == 1
    assert session.query(Job).filter(Job.account_plan_id.is_not(None)).count() == 0


def test_paths_drop_accounts_the_creator_cannot_reach_or_monetize(client, session, database_url, tmp_path, claude):
    networks_study(session)
    countries = Study(view="countries", state=StudyState.DONE, subjects=["BR"],
                      finished_at=datetime.now(UTC))
    countries.items.append(StudyItem(subject="BR", label="Brasil", monetization_level="alto", monetization_score=60,
                                     details={"posting": {"tiktok": {"reach": "não", "monetization": "não"}}}))
    session.add(countries)
    session.commit()
    client.post("/growth", data={"goals": ["renda-rapida"]})
    run_queue(session, database_url, tmp_path)
    analysis = session.query(GrowthAnalysis).one()
    assert analysis.context["countries"][0]["posting_from_creator_country"]["tiktok"]["reach"] == "não"
    rapid = analysis.paths[0]
    assert rapid["accounts"] == [] and "não alcança ou não ganha" in rapid["dropped"][0]


def test_choosing_needs_a_ready_analysis_and_a_known_path(client, session, database_url, tmp_path, claude):
    analysis = analysis_with_path(client, session, database_url, tmp_path, claude)
    client.post(f"/growth/{analysis.id}/choose", data={"goal": "menos-trabalho"})
    assert session.query(AccountPlan).count() == 0


def active_plan(session, followers=1200, current_phase=0, started_days_ago=0):
    item = account(session, followers)
    phases = [dict(phase, milestones=[dict(milestone, achieved_at=None, evidence="")
                                      for milestone in phase["milestones"]],
                   strategies=[name for name in phase["strategies"] if name == "viral"])
              for phase in PLAN["phases"]]
    for milestone in phases[1]["milestones"]:
        if milestone["metric"] not in {"followers", "views_30d"}:
            milestone["metric"], milestone["basis"] = "manual", "inferido"
    plan = AccountPlan(account_id=item.id, version=1, origin="path", state=PlanState.ACTIVE, 
                       country="BR", niche_key="curiosidades", niche_name="Curiosidades", audience="jovens",
                       editorial_line="fatos curtos", videos_per_week=7, strategies=["viral"], phases=phases,
                       current_phase=current_phase,
                       phase_started_at=datetime.now(UTC) - timedelta(days=started_days_ago),
                       finished_at=datetime.now(UTC))
    session.add(plan)
    session.commit()
    return item, plan


def test_account_page_shows_phases_and_milestones(client, session):
    item, plan = active_plan(session, current_phase=1)
    page = client.get(f"/accounts/{item.id}").text
    assert "fase atual · 2 de 3" in page and "Qualificação" in page
    assert "10.000 seguidores" in page and "100.000 views em 30 dias" in page
    assert "concluída" in page and "próxima" in page and "se atrasar Qualificação" in page


def test_editing_the_plan_creates_a_new_version_and_keeps_the_niche(client, session):
    item, plan = active_plan(session, current_phase=1)
    page = client.get(f"/accounts/{item.id}/plan/edit").text
    assert 'name="target-1-0"' in page and 'name="target-1-2"' not in page
    response = client.post(f"/accounts/{item.id}/plan", data={
        "audience": "adultos curiosos", "editorial_line": "", "videos_per_week": "10", "strategies": ["viral"],
        "weeks-1": "10", "videos-1": "9", "target-1-0": "12.000", "niche_key": "financas"}, follow_redirects=False)
    assert response.status_code == 303
    session.expire_all()
    old, new = session.query(AccountPlan).order_by(AccountPlan.version).all()
    assert old.state == PlanState.SUPERSEDED and new.state == PlanState.ACTIVE and new.origin == "manual"
    assert (new.version, new.audience, new.editorial_line, new.videos_per_week) == (
        2, "adultos curiosos", "fatos curtos", 10)
    assert new.niche_key == "curiosidades" and new.current_phase == 1
    assert new.phases[1]["expected_weeks"] == 10 and new.phases[1]["videos_per_week"] == 9
    assert new.phases[1]["milestones"][0]["target"] == 12000 and old.phases[1]["milestones"][0]["target"] == 10000
    assert "Editado à mão." in client.get(f"/accounts/{item.id}").text


def test_editing_refuses_bad_numbers_and_unknown_strategies(client, session):
    item, plan = active_plan(session)
    response = client.post(f"/accounts/{item.id}/plan", data={"videos_per_week": "0"})
    assert response.status_code == 422 and "vídeos por semana" in response.text
    response = client.post(f"/accounts/{item.id}/plan", data={"videos_per_week": "3", "strategies": ["nada"]})
    assert response.status_code == 422 and "estratégia desconhecida: nada" in response.text
    assert session.query(AccountPlan).count() == 1


def test_measurements_mark_milestones_and_advance_phases(client, session):
    item, plan = active_plan(session, followers=500)
    response = client.post(f"/accounts/{item.id}/metrics", data={"followers": "1.500", "views_30d": "120000"})
    assert response.headers.get("HX-Refresh") == "true"
    session.expire_all()
    plan = session.get(AccountPlan, plan.id)
    assert plan.current_phase == 1
    arranque, qualification = plan.phases[0], plan.phases[1]
    assert arranque["completed_at"] and arranque["milestones"][0]["achieved_at"]
    assert "1.500 seguidores na medição de" in arranque["milestones"][0]["evidence"]
    assert [bool(milestone["achieved_at"]) for milestone in qualification["milestones"]] == [False, True, False]
    page = client.get(f"/accounts/{item.id}").text
    assert "fase atual · 2 de 3" in page and "1.500 de 10.000 · 15%" in page
    assert "Fase Arranque concluída; começa a fase Qualificação." in page

    response = client.post(f"/accounts/{item.id}/metrics", data={"followers": "1.600"})
    assert response.headers.get("HX-Refresh") is None


def test_manual_milestones_complete_the_phase_and_the_plan(client, session):
    item, plan = active_plan(session, followers=20000, current_phase=1)
    client.post(f"/accounts/{item.id}/metrics", data={"followers": "20000", "views_30d": "200000"})
    session.expire_all()
    assert session.get(AccountPlan, plan.id).current_phase == 1

    client.post(f"/accounts/{item.id}/plan/milestones/1/2")
    session.expire_all()
    plan = session.get(AccountPlan, plan.id)
    assert plan.current_phase == 2 and plan.phases[1]["milestones"][2]["evidence"] == "marcado à mão"

    client.post(f"/accounts/{item.id}/plan/milestones/1/0")
    client.post(f"/accounts/{item.id}/plan/milestones/2/0")
    session.expire_all()
    plan = session.get(AccountPlan, plan.id)
    assert plan.phases[2]["completed_at"] and plan.current_phase == 2
    assert "Plano concluído" in client.get(f"/accounts/{item.id}").text


def test_late_phase_is_off_track(client, session):
    item, plan = active_plan(session, followers=10, started_days_ago=40)
    page = client.get(f"/accounts/{item.id}").text
    assert "Fora do previsto" in page and "se atrasar Arranque, mude o gancho" in page
    assert "fase 1: Arranque" in client.get("/accounts").text


def test_revision_drafts_a_new_version_with_the_progress_and_keeps_the_niche(client, session, database_url, tmp_path,
                                                                             claude):
    networks_study(session)
    item, plan = active_plan(session, followers=10, started_days_ago=40)
    client.post(f"/accounts/{item.id}/metrics", data={"followers": "1200"})
    assert "Revisar plano" in client.get(f"/accounts/{item.id}").text
    client.post(f"/accounts/{item.id}/plan/revise", data={"instructions": "só consigo 5 por semana; mude para finanças"})
    response = client.post(f"/accounts/{item.id}/plan/revise", data={"instructions": ""}, follow_redirects=True)
    assert "já tem uma versão do plano sendo montada" in response.text
    revision = session.query(AccountPlan).filter_by(version=2).one()
    assert (revision.state, revision.origin, revision.niche_key) == (PlanState.DRAFTING, "revision", "curiosidades")
    assert revision.model == studio_settings().growth_model

    run_queue(session, database_url, tmp_path)
    session.expire_all()
    old, new = session.query(AccountPlan).order_by(AccountPlan.version).all()
    assert old.state == PlanState.SUPERSEDED and new.state == PlanState.ACTIVE
    system, user, output, web_search = claude.calls[-1]
    assert "## Revisão" in system and "## Dinheiro primeiro" in system and "só consigo 5 por semana" in user
    assert "Fase Arranque concluída" in user and '"current_phase": 1' in user
    assert new.phases[0]["milestones"][0]["achieved_at"] is None
    assert new.niche_key == "curiosidades" and new.request.startswith("só consigo")
    assert "Pedido: só consigo" in client.get(f"/accounts/{item.id}").text


def test_revision_needs_an_active_plan(client, session):
    item = account(session)
    response = client.post(f"/accounts/{item.id}/plan/revise", data={}, follow_redirects=True)
    assert "a conta não tem plano ativo para revisar" in response.text


def test_a_path_can_be_revised_and_keeps_its_versions(client, session, database_url, tmp_path, claude):
    analysis = analysis_with_path(client, session, database_url, tmp_path, claude)
    response = client.post(f"/growth/{analysis.id}/paths/renda-rapida/revise", data={"instructions": ""},
                           follow_redirects=True)
    assert "diga o que mudar no caminho" in response.text
    client.post(f"/growth/{analysis.id}/paths/renda-rapida/revise",
                data={"instructions": "sem lives, só vídeos", "web_searches": "2"})
    response = client.post(f"/growth/{analysis.id}/paths/renda-rapida/revise",
                           data={"instructions": "outra coisa"}, follow_redirects=True)
    assert "já tem um caminho sendo ajustado" in response.text
    session.expire_all()
    assert session.get(GrowthAnalysis, analysis.id).paths[0]["revising"]["web_searches"] == 2
    assert "Ajustando o caminho" in client.get(f"/growth/{analysis.id}").text
    claude.revised_title = "Sem lives"

    run_queue(session, database_url, tmp_path)
    session.expire_all()
    analysis = session.get(GrowthAnalysis, analysis.id)
    assert analysis.state == GrowthState.DONE
    path = analysis.paths[0]
    assert path["title"] == "Sem lives" and path["goal"] == "renda-rapida" and "revising" not in path
    assert path["versions"][0]["title"] == "Caminho renda-rapida"
    assert path["versions"][0]["replaced_by_request"] == "sem lives, só vídeos"
    system, user, output, web_search = claude.calls[-1]
    assert output is PathOutput and "Alteração de um caminho" in system and "## Dinheiro primeiro" in system
    assert web_search.max_uses == 2
    assert "sem lives, só vídeos" in user and '"title": "Caminho renda-rapida"' in user
    page = client.get(f"/growth/{analysis.id}").text
    assert "Sem lives" in page and "Versões anteriores (1)" in page


def test_a_failed_path_revision_keeps_the_path(client, session, database_url, tmp_path, claude):
    analysis = analysis_with_path(client, session, database_url, tmp_path, claude)
    claude.fail_paths = True
    client.post(f"/growth/{analysis.id}/paths/renda-rapida/revise", data={"instructions": "sem lives"})
    run_queue(session, database_url, tmp_path)
    session.expire_all()
    analysis = session.get(GrowthAnalysis, analysis.id)
    path = analysis.paths[0]
    assert analysis.state == GrowthState.DONE and path["title"] == "Caminho renda-rapida"
    assert "revising" not in path and "fora do ar" in path["revision_error"]


def test_preferences_reach_every_step_and_prefill_the_next_analysis(client, session, database_url, tmp_path, claude):
    networks_study(session)
    assert 'name="preferences" rows="4" placeholder' in client.get("/growth/new").text
    client.post("/growth", data={"goals": ["renda-rapida"], "preferences": "  não faço lives  "})
    run_queue(session, database_url, tmp_path)
    analysis = session.query(GrowthAnalysis).one()
    assert analysis.preferences == "não faço lives"
    precedents_call, paths_call = claude.calls
    assert "Restrições e preferências do criador" in precedents_call[1] and "não faço lives" in precedents_call[1]
    assert "não faço lives" in paths_call[1]

    client.post(f"/growth/{analysis.id}/choose", data={"goal": "renda-rapida"})
    run_queue(session, database_url, tmp_path)
    assert "não faço lives" in claude.calls[-1][1]
    assert "não faço lives" in client.get(f"/growth/{analysis.id}").text
    assert ">não faço lives</textarea>" in client.get("/growth/new").text
