from datetime import UTC, datetime, timedelta

from app.config import settings
from app.models import Account, AccountMetric, GrowthAnalysis, GrowthState, Job, Study, StudyItem, StudyState
from app.worker import ClaimJob, RunJob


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


def test_analysis_runs_in_the_queue_with_the_context(client, session, database_url, tmp_path):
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
