import pytest

from app.ai.claude import ClaudeUsage, StructuredResult, WebSource
from app.lib.trends import Headline
from app.lib.youtube import PopularVideo
from app.models import Category, Study, StudyState
from app.services.studies.study_outputs import NicheCountriesOutput, NicheCountryOutput, NicheIdentityOutput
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
        if output is NicheCountriesOutput:
            countries = [{"country": "us", "term": "bass fishing", "why": "CPM alto"},
                         {"country": "ZZ", "term": "x", "why": "não existe"},
                         {"country": "BR", "term": "pesca esportiva", "why": "público enorme"},
                         {"country": "DE", "term": "Angeln", "why": "fica de fora"}]
            return StructuredResult(output.model_validate({"summary": "EUA e Brasil", "countries": countries,
                                                           "sources": []}), usage, [])
        country = "US" if "(US)" in user else "BR"
        result = {"summary": f"pesca em {country}", "value": sub(70 if country == "US" else 40),
                  "potential": sub(65), "raw_values": ["CPM US$ 8 (YouTube, 2026)"],
                  "posting": [{"network": "TikTok", "reach": "parcial", "monetization": "Não", "how": "conta local",
                               "source_url": "", "official": False}],
                  "networks": [{"key": "youtube", "hype": sub(80), "monetization": sub(60)},
                               {"key": "tiktok", "hype": sub(55, False), "monetization": sub(30)},
                               {"key": "orkut", "hype": sub(99), "monetization": sub(99)}],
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
    monkeypatch.setattr("app.services.studies.call_research.study_generator", lambda model, effort, batch=False: fake)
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
    assert "country_count" not in study.parameters and study.parameters["auto"] is False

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
    assert items["US"].details["country_potential"]["score"] == 65
    assert items["US"].details["network_monetization"]["youtube"]["score"] == 60
    assert items["US"].details["posting"]["tiktok"] == {"reach": "parcial", "monetization": "não", "how": "conta local",
                                                       "source_url": "", "official": False, "measured": False}
    assert not any(call[3] is NicheCountriesOutput for call in niche.calls)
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
    assert "Potencial do país" in page and "Postar daqui: alcance parcial, ganho não" in page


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


def test_niche_study_finds_the_best_countries_by_itself(client, session, database_url, niche, tmp_path):
    response = client.post("/studies/niche", data={"niche": "pesca esportiva", "country_mode": "auto",
                                                   "countries": ["FR"], "subjects": ["youtube"], "country_count": "2",
                                                   "choose_searches": "3"}, follow_redirects=False)
    assert response.status_code == 303
    study = session.query(Study).one()
    assert study.parameters["auto"] is True and study.parameters["countries"] == []
    assert study.max_web_searches == 3 + 4 * 2

    run_queue(session, database_url, tmp_path)
    session.refresh(study)
    assert study.state == StudyState.DONE and study.parameters["countries"] == ["US", "BR"]
    assert {item.subject for item in study.items} == {"US", "BR"}
    us = next(item for item in study.items if item.subject == "US")
    assert us.details["choice"] == "CPM alto" and "EUA e Brasil" in study.summary
    assert niche.news.calls == [("bass fishing", "US"), ("pesca esportiva", "BR")]
    choose = next(call for call in niche.calls if call[3] is NicheCountriesOutput)
    assert "Escolha até 2 países desta lista" in choose[1] and "- BR: Brasil" in choose[1]
    assert "Por que este país:" in client.get(f"/studies/{study.id}").text
    page = client.get("/studies/niche/new").text
    assert 'value="auto"' in page and "Achar os melhores" in page


def test_categories_rank_with_niche_studies_alone_and_prefer_the_latest_measure(client, session):
    from datetime import UTC, datetime, timedelta

    from app.models import StudyItem
    from app.services.categories import RankCategoryCombinations
    fishing = Category(slug="pesca", name="Pesca")
    session.add(fishing)
    session.flush()
    old = datetime.now(UTC) - timedelta(days=3)
    topics = Study(view="topics", country="BR", state=StudyState.DONE, subjects=["tiktok"], finished_at=old,
                   items=[StudyItem(subject="tucunare", label="Tucunaré", category_id=fishing.id, monetization_score=10,
                                    monetization_level="baixo",
                                    details={"value": sub(10), "networks": {"tiktok": {"score": 20}}})])
    niche_details = {"value": sub(60), "country_potential": sub(50),
                     "networks": {"tiktok": {"score": 90}, "youtube": {"score": 40}},
                     "network_monetization": {"tiktok": sub(30), "youtube": sub(80)},
                     "posting": {"youtube": {"reach": "não", "monetization": "não"}}}
    niche_study = Study(view="niche", state=StudyState.DONE, subjects=["tiktok", "youtube"],
                        finished_at=datetime.now(UTC), parameters={"niche": "pesca", "countries": ["BR", "US"]},
                        items=[StudyItem(subject="BR", label="Brasil", category_id=fishing.id, monetization_score=60,
                                         monetization_level="alto", details=niche_details),
                               StudyItem(subject="US", label="EUA", category_id=fishing.id, monetization_score=60,
                                         monetization_level="alto", details={**niche_details, "posting": {}})])
    session.add_all([topics, niche_study])
    session.commit()

    overview = next(item for item in RankCategoryCombinations(session).execute() if item.category.slug == "pesca")
    combos = {(combo.country, combo.network): combo for combo in overview.combinations}
    assert set(combos) == {("BR", "tiktok"), ("US", "tiktok"), ("US", "youtube")}
    brazil = combos[("BR", "tiktok")]
    assert brazil.missing == [] and brazil.parts["value"].score == 60 and brazil.parts["hype"].score == 90
    assert brazil.parts["country"].study_id == niche_study.id and brazil.parts["network"].score == 30
    assert brazil.score == round((60 * 40 + 30 * 30 + 50 * 20 + 90 * 10) / 100)
    assert overview.blocked == ["BR · YouTube"] and overview.value_study_id == niche_study.id
    page = client.get("/studies/categories").text
    assert "Sem estudo" not in page and 'href="/studies/niche/new"' in page
    assert 'href="/studies/niche/new?niche=Pesca"' in page and "Estudos de nicho (1)" in page
    assert f'href="/studies/{niche_study.id}"' in page


def test_a_hyped_niche_that_does_not_pay_is_held_by_the_money_cap(client, session):
    from datetime import UTC, datetime

    from app.models import StudyItem
    from app.services.categories import RankCategoryCombinations
    memes = Category(slug="memes", name="Memes")
    session.add(memes)
    session.flush()
    details = {"value": sub(0), "country_potential": sub(100), "networks": {"tiktok": {"score": 100}},
               "network_monetization": {"tiktok": sub(0)}, "posting": {}}
    session.add(Study(view="niche", state=StudyState.DONE, subjects=["tiktok"], finished_at=datetime.now(UTC),
                      parameters={"niche": "memes", "countries": ["BR"]},
                      items=[StudyItem(subject="BR", label="Brasil", category_id=memes.id, monetization_score=0,
                                       monetization_level="baixo", details=details)]))
    session.commit()

    overview = next(item for item in RankCategoryCombinations(session).execute() if item.category.slug == "memes")
    combination = overview.combinations[0]
    assert combination.score == 25 and combination.money_cap == 25
    assert "Limitada pelo dinheiro" in client.get("/studies/categories").text
