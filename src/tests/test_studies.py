import pytest

from app.ai.claude import ClaudeCallFailed, ClaudeUsage, StructuredResult, WebSource
from app.config import settings
from app.models import Job, LlmCall, Study, StudyState
from app.services.studies import LoadStudyPrompt, ReadStudyParameters, RequestStudy
from app.services.studies.study_outputs import CountryOutput
from app.worker import ClaimJob, RunJob

RESULT = {"summary": "TikTok e YouTube pagam; Instagram está parado.", "items": [
    {"key": "tiktok", "name": "TikTok", "verified": True, "monetization_score": 80,
     "rationale": "programa aberto no Brasil", "trend": "subindo",
     "programs": [{"name": "Creator Rewards", "requirements": ["10 mil seguidores"], "payout": "US$ 0,30 por mil",
                   "eligible_from_creator_country": True}],
     "sources": [{"url": "https://example.com/tiktok", "title": "Ajuda", "official": True}]},
    {"key": "youtube", "name": "YouTube", "verified": True, "monetization_score": 49,
     "rationale": "Shorts paga pouco", "trend": "estável", "programs": [], "sources": []},
    {"key": "kwai", "name": "Kwai", "verified": False, "monetization_score": 130,
     "rationale": "nota fora da escala", "trend": "", "programs": [], "sources": []}]}
COUNTRIES = {"summary": "Alemanha paga mais.", "items": [
    {"key": "DE", "name": "Alemanha", "verified": True, "monetization_score": 85, "rationale": "CPM alto",
     "trend": "subindo", "language": "alemão", "audience": "grande", "reach": "legendas em alemão",
     "payouts": [{"network": "TikTok", "payout": "US$ 0,80 por mil"}],
     "sources": [{"url": "https://example.com/de", "title": "RPM por país", "official": False}]},
    {"key": "BR", "name": "Brasil", "verified": True, "monetization_score": 30, "rationale": "CPM baixo",
     "trend": "estável", "language": "português", "audience": "enorme", "reach": "é o país do criador",
     "payouts": [], "sources": [{"url": "https://example.com/br", "title": "RPM Brasil", "official": False}]}]}


class FakeResearch:
    def __init__(self):
        self.calls = []
        self.scores = {}
        self.failing = set()

    def execute(self, system, user, output, web_search=None):
        self.calls.append((system, user, web_search))
        usage = ClaudeUsage("claude-haiku-5-5", 20000, 3000, 1000, web_searches=7)
        if output is CountryOutput:
            item = next(item for item in COUNTRIES["items"] if f"- {item['key']}:" in user)
            if item["key"] in self.failing:
                raise ClaudeCallFailed("sem resposta", ClaudeUsage("claude-haiku-5-5", 500, 0, 5), permanent=True)
            score = self.scores.get(item["key"], item["monetization_score"])
            return StructuredResult(output.model_validate({**item, "monetization_score": score}), usage,
                                    [WebSource(f"https://example.com/{item['key']}", "Página")])
        result = {**RESULT, "items": [{**item, "monetization_score": self.scores.get(item["key"],
                                                                                     item["monetization_score"])}
                                      for item in RESULT["items"]]}
        return StructuredResult(output.model_validate(result), usage, [WebSource("https://example.com/a", "Página A")])


class FailingResearch:
    def execute(self, system, user, output, web_search=None):
        raise ClaudeCallFailed("chave recusada", ClaudeUsage("claude-opus-5-5", 10, 0, 5), permanent=True)


@pytest.fixture
def research(monkeypatch):
    fake = FakeResearch()
    monkeypatch.setattr("app.services.studies.run_study.study_generator", lambda model, effort: fake)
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


def test_scale_turns_score_into_level():
    scale = LoadStudyPrompt().execute("networks").scale
    assert [scale.level_for(score) for score in (0, 24, 25, 49, 50, 74, 75, 100)] == [
        "baixo", "baixo", "medio", "medio", "alto", "alto", "bombando", "bombando"]


ALL = {"subjects": ["tiktok", "youtube", "instagram", "facebook", "kwai"]}


def test_networks_study_runs_in_the_queue(client, session, database_url, research, tmp_path):
    client.post("/studies/networks", data={**ALL, "model": "claude-sonnet-5-5", "web_searches": "5",
                                           "effort": "low"})
    study = session.query(Study).one()
    assert study.state == StudyState.QUEUED and session.query(Job).one().study_id == study.id
    assert (study.model, study.max_web_searches, study.effort) == ("claude-sonnet-5-5", 5, "low")

    run_queue(session, database_url, tmp_path)
    session.refresh(study)
    assert study.state == StudyState.DONE and study.web_searches == 7
    assert [(item.subject, item.monetization_level, item.monetization_score) for item in study.items] == [
        ("kwai", "bombando", 100), ("tiktok", "bombando", 80), ("youtube", "medio", 49)]
    assert not any(item.is_carried for item in study.items)
    tiktok = next(item for item in study.items if item.subject == "tiktok")
    assert tiktok.details["programs"][0]["name"] == "Creator Rewards" and tiktok.details["verified"]
    youtube = next(item for item in study.items if item.subject == "youtube")
    assert youtube.details["verified"] is False
    assert "não verificado" in client.get(f"/studies/{study.id}").text
    assert study.sources == [{"url": "https://example.com/a", "title": "Página A"}]
    assert "Escala" in study.prompt_text
    assert session.query(LlmCall).one().study_id == study.id and study.cost_usd > 0

    system, user, web_search = research.calls[0]
    assert "- tiktok: TikTok" in user and web_search.max_uses == 5 and "até 5 buscas" in user


def test_partial_update_copies_the_rest_with_the_original_study(client, session, database_url, research, tmp_path):
    client.post("/studies/networks", data=ALL)
    run_queue(session, database_url, tmp_path)
    research.scores = {"tiktok": 30, "youtube": 90, "kwai": 10}
    client.post("/studies/networks", data={"subjects": ["tiktok"]})
    run_queue(session, database_url, tmp_path)
    client.post("/studies/networks", data={"subjects": ["youtube"]})
    run_queue(session, database_url, tmp_path)

    first, second, third = session.query(Study).order_by(Study.id).all()
    scores = {item.subject: (item.monetization_score, item.measured_in_study_id) for item in third.items}
    assert scores == {"youtube": (90, None), "tiktok": (30, second.id), "kwai": (100, first.id)}
    assert "- youtube: YouTube" in research.calls[2][1] and "tiktok" not in research.calls[2][1]
    page = client.get("/studies/networks").text
    assert "desatualizado" in page and f"#{first.id}" in page


def test_form_uses_cheap_defaults_and_refuses_bad_input(client, session, research):
    page = client.get("/studies/networks/new").text
    assert 'value="claude-sonnet-5-5" selected' in page and 'value="tiktok" checked' in page
    assert client.post("/studies/networks", data={"subjects": []}).status_code == 422
    assert client.post("/studies/networks", data={**ALL, "web_searches": "99"}).status_code == 422
    assert client.post("/studies/networks", data={**ALL, "model": "gpt"}).status_code == 422
    assert client.post("/studies/networks", data={"subjects": ["orkut"]}).status_code == 422
    assert session.query(Study).count() == 0


def test_new_study_keeps_history_and_becomes_current(client, session, database_url, research, tmp_path):
    client.post("/studies/networks", data=ALL)
    run_queue(session, database_url, tmp_path)
    client.post("/studies/networks", data=ALL)
    run_queue(session, database_url, tmp_path)

    first, second = session.query(Study).order_by(Study.id).all()
    assert first.state == second.state == StudyState.DONE and len(first.items) == 3
    page = client.get("/studies/networks").text
    assert f"Estudo #{second.id}" in page and "Histórico" in page
    assert "anterior" in client.get(f"/studies/{first.id}").text
    assert "atual" in client.get(f"/studies/{second.id}").text


def test_only_one_study_per_view_at_a_time(session, research):
    parameters = ReadStudyParameters().execute()
    RequestStudy(session).execute("a", "networks", ["tiktok"], parameters)
    with pytest.raises(ValueError):
        RequestStudy(session).execute("a", "networks", ["youtube"], parameters)


def test_failed_study_keeps_the_error_and_the_cost(client, session, database_url, monkeypatch, tmp_path):
    monkeypatch.setattr("app.services.studies.run_study.study_generator", lambda model, effort: FailingResearch())
    client.post("/studies/networks", data=ALL)
    run_queue(session, database_url, tmp_path)

    study = session.query(Study).one()
    assert study.state == StudyState.FAILED and "chave recusada" in study.last_error
    assert session.query(LlmCall).one().study_id == study.id
    assert "falhou" in client.get(f"/studies/{study.id}").text


def test_unknown_view_is_not_found(client):
    assert client.get("/studies/planetas").status_code == 404


def test_countries_study_starts_with_brazil_and_keeps_the_others(client, session, database_url, research, tmp_path):
    page = client.get("/studies/countries/new").text
    assert 'value="BR" checked' in page and 'value="DE" checked' not in page and 'value="DE"' in page
    assert "Buscas por país" in page and 'name="web_searches" min="1" max="30" value="5"' in page

    client.post("/studies/countries", data={"subjects": ["BR", "DE"]})
    run_queue(session, database_url, tmp_path)
    research.scores = {"BR": 40}
    client.post("/studies/countries", data={"subjects": ["BR"]})
    run_queue(session, database_url, tmp_path)

    first, second = session.query(Study).order_by(Study.id).all()
    assert [(item.subject, item.monetization_score, item.measured_in_study_id) for item in second.items] == [
        ("DE", 85, first.id), ("BR", 40, None)]
    germany = second.items[0]
    assert germany.details["payouts"][0]["network"] == "TikTok" and germany.details["language"] == "alemão"
    assert len(research.calls) == 3 and all(call[2].max_uses == 5 for call in research.calls)
    germany_call = research.calls[0][1]
    assert "Redes de vídeo curto que interessam: TikTok" in germany_call
    assert "- DE: Alemanha" in germany_call and "- BR:" not in germany_call
    assert session.query(LlmCall).filter(LlmCall.study_id == first.id).count() == 2
    page = client.get("/studies/countries").text
    assert "Alemanha" in page and "desatualizado" in page and "US$ 0,80 por mil" in page


def test_a_failing_country_keeps_the_others_and_the_previous_value(client, session, database_url, research,
                                                                   tmp_path):
    client.post("/studies/countries", data={"subjects": ["BR", "DE"]})
    run_queue(session, database_url, tmp_path)
    research.failing = {"DE"}
    research.scores = {"BR": 50}
    client.post("/studies/countries", data={"subjects": ["BR", "DE"]})
    run_queue(session, database_url, tmp_path)

    first, second = session.query(Study).order_by(Study.id).all()
    assert second.state == StudyState.DONE and "DE: sem resposta" in second.last_error
    assert {item.subject: item.measured_in_study_id for item in second.items} == {"DE": first.id, "BR": None}
    assert session.query(LlmCall).filter(LlmCall.study_id == second.id).count() == 2
    assert "Parte do estudo falhou" in client.get(f"/studies/{second.id}").text

    research.failing = {"BR", "DE"}
    client.post("/studies/countries", data={"subjects": ["BR", "DE"]})
    run_queue(session, database_url, tmp_path)
    third = session.query(Study).order_by(Study.id.desc()).first()
    assert third.state == StudyState.FAILED
