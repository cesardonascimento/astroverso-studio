import pytest

from app.ai.claude import ClaudeUsage, StructuredResult, WebSource
from app.lib.trends import Headline
from app.lib.youtube import PopularVideo
from app.models import Category, Study, StudyState
from app.services.studies.study_outputs import NicheCountryOutput, NicheIdentityOutput
from tests.test_studies import run_queue


def sub(score, measured=True):
    return {"score": score, "evidence": f"evidência {score}", "measured": measured}


class FakeNicheResearch:
    def __init__(self):
        self.calls = []
        self.identity = {"specific": True, "reason": "é um nicho",
                         "category": {"key": "pesca-esportiva", "name": "Pesca esportiva", "description": "pesca",
                                      "parent": {"key": "esportes", "name": "Esportes"}},
                         "terms": [{"country": "BR", "term": "pesca esportiva"}, {"country": "US", "term": "bass fishing"}]}

    def execute(self, system, user, output, web_search=None):
        self.calls.append((system, user, web_search, output))
        usage = ClaudeUsage("claude-haiku-5-5", 1000, 100, 10, web_searches=2)
        if output is NicheIdentityOutput:
            return StructuredResult(output.model_validate(self.identity), usage, [])
        country = "US" if "(US)" in user else "BR"
        result = {"summary": f"pesca em {country}", "value": sub(70 if country == "US" else 40),
                  "raw_values": ["CPM US$ 8 (YouTube, 2026)"],
                  "networks": [{"key": "youtube", "hype": sub(80)}, {"key": "tiktok", "hype": sub(55, False)},
                               {"key": "orkut", "hype": sub(99)}],
                  "topics": [{"name": "Temporada do tucunaré", "why": "começou", "angle": "dicas"}],
                  "sources": [{"url": f"https://example.com/{country}", "title": "Fonte", "official": False}]}
        return StructuredResult(output.model_validate(result), usage, [WebSource("https://example.com/web", "Web")])


class FakeNewsSearch:
    def __init__(self):
        self.calls = []

    def execute(self, term, country):
        self.calls.append((term, country))
        return [Headline(f"Notícia de {term}", "https://example.com/n", "Jornal", "hoje")]


class FakeVideoSearch:
    def execute(self, term, country, language):
        return [PopularVideo(f"Vídeo de {term}", "Canal", "", 50000, 900, 40, "2026-11-20",
                             "https://www.youtube.com/watch?v=x")]


@pytest.fixture
def niche(monkeypatch):
    fake = FakeNicheResearch()
    news = FakeNewsSearch()
    monkeypatch.setattr("app.services.studies.call_research.study_generator", lambda model, effort: fake)
    monkeypatch.setattr("app.services.studies.collect_niche_signals.news_search", lambda: news)
    monkeypatch.setattr("app.services.studies.collect_niche_signals.video_search", lambda: FakeVideoSearch())
    fake.news = news
    return fake


def test_niche_study_identifies_the_niche_and_measures_each_country(client, session, database_url, niche, tmp_path):
    sports = Category(slug="esportes", name="Esportes")
    session.add(sports)
    session.flush()
    session.add(Category(slug="futebol", name="Futebol", parent_id=sports.id))
    session.commit()

    page = client.get("/studies/niche/new?niche=Futebol").text
    assert 'value="Futebol"' in page and '<option value="Futebol">' in page and 'name="countries"' in page
    response = client.post("/studies/niche", data={"niche": "  pesca   esportiva ", "countries": ["BR", "US"],
                                                   "subjects": ["youtube", "tiktok"]}, follow_redirects=False)
    assert response.status_code == 303
    study = session.query(Study).one()
    assert study.view == "niche" and study.parameters["niche"] == "pesca esportiva"
    assert study.parameters["countries"] == ["BR", "US"] and study.subjects == ["tiktok", "youtube"]

    run_queue(session, database_url, tmp_path)
    session.refresh(study)
    assert study.state == StudyState.DONE and study.parameters["category"] == "pesca-esportiva"
    fishing = session.query(Category).filter_by(slug="pesca-esportiva").one()
    assert fishing.parent.slug == "esportes"
    items = {item.subject: item for item in study.items}
    assert items["US"].monetization_score == 70 and items["BR"].monetization_score == 40
    assert items["US"].category_id == fishing.id and items["US"].hype_score == 80
    assert set(items["US"].details["networks"]) == {"youtube", "tiktok"}
    assert items["US"].details["topics"][0]["name"] == "Temporada do tucunaré"
    assert niche.news.calls == [("pesca esportiva", "BR"), ("bass fishing", "US")]
    assert study.signals["countries"]["US"]["videos"][0]["views"] == 50000

    identify = niche.calls[0]
    assert identify[3] is NicheIdentityOutput and identify[2] is None
    assert "Nicho digitado: pesca esportiva" in identify[1] and "  - futebol: Futebol" in identify[1]
    country_call = next(call for call in niche.calls if "(US)" in call[1])
    assert country_call[3] is NicheCountryOutput and country_call[2].country == "US"
    assert "Vídeo de bass fishing · Canal · 50000 visualizações" in country_call[1]
    assert "Nicho: Pesca esportiva (categoria: Esportes)" in country_call[1]

    page = client.get(f"/studies/{study.id}").text
    assert "Estudo #" in page and "pesca esportiva" in page and "Valor do nicho" in page
    assert "Temporada do tucunaré" in page and 'href="/studies/categories"' in page


def test_a_broad_niche_fails_with_the_reason(client, session, database_url, niche, tmp_path):
    niche.identity = {**niche.identity, "specific": False, "reason": "esportes é uma categoria: estude futebol"}
    client.post("/studies/niche", data={"niche": "esportes", "countries": ["BR"], "subjects": ["youtube"]})
    run_queue(session, database_url, tmp_path)
    study = session.query(Study).one()
    assert study.state == StudyState.FAILED and "largo demais" in study.last_error
    assert "estude futebol" in client.get(f"/studies/{study.id}").text
    assert len(niche.calls) == 1


def test_niche_form_refuses_bad_input(client, session, niche):
    data = {"niche": "pesca", "countries": ["BR"], "subjects": ["youtube"]}
    assert "digite o nicho" in client.post("/studies/niche", data={**data, "niche": " "}).text
    assert "pelo menos um país" in client.post("/studies/niche", data={**data, "countries": []}).text
    assert "no máximo 5 países" in client.post("/studies/niche", data={
        **data, "countries": ["BR", "US", "DE", "FR", "IT", "ES"]}).text
    assert "pelo menos uma rede" in client.post("/studies/niche", data={**data, "subjects": []}).text
    client.post("/studies/niche", data=data)
    assert "em andamento" in client.post("/studies/niche", data=data).text
    assert session.query(Study).count() == 1
