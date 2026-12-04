from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import httpx
import pytest

from app.ai.claude import ClaudeCallFailed, ClaudeUsage, StructuredResult, WebSource
from app.config import settings
from app.services.settings import studio_settings
from app.lib.trends import Headline, NewsLink, SearchTrend, WikipediaArticle
from app.lib.youtube import PopularVideo
from app.models import Job, LlmCall, Study, StudyState
from app.services.studies import LoadStudyPrompt, ReadStudyParameters, RequestStudy
from app.models import Category, StudyItem
from app.services.studies.study_outputs import (CategoryValuesOutput, CountryProfileOutput, TrendsOutput,
                                              ValueComparisonOutput)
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


def sub(score, measured=True):
    return {"score": score, "evidence": f"evidência {score}", "measured": measured}


VALUES = {"DE": {"key": "DE", "name": "Alemanha", "value": sub(80), "raw_values": ["YouTube Shorts US$ 0,16"],
                 "sources": [{"url": "https://example.com/rpm", "title": "RPM por país", "official": False}]},
          "BR": {"key": "BR", "name": "Brasil", "value": sub(20), "raw_values": [], "sources": []}}
PROFILES = {
    "DE": {"key": "DE", "name": "Alemanha", "rationale": "rico e grande", "audience": sub(60), "growth": sub(40),
           "access": sub(30, measured=False), "language": "alemão", "trend": "loja chegando",
           "networks": [{"network": "TikTok", "users": "23,7 milhões", "growth": "+5%"}],
           "posting": [{"network": "TikTok", "reach": "Parcial", "monetization": "não",
                        "how": "o TikTok mostra os vídeos pela região da conta", "source_url": "https://example.com/tt",
                        "official": True},
                       {"network": "YouTube", "reach": "sim", "monetization": "sim", "how": "o YouTube é global",
                        "source_url": "", "official": True},
                       {"network": "Orkut", "reach": "sim", "monetization": "sim", "how": "x", "source_url": "",
                        "official": False}],
           "sources": [{"url": "https://example.com/de", "title": "Digital 2026 Germany", "official": False}]},
    "BR": {"key": "BR", "name": "Brasil", "rationale": "enorme e acessível", "audience": sub(90), "growth": sub(50),
           "access": sub(100, measured=False), "language": "português", "trend": "estável", "networks": [],
           "posting": [],
           "sources": [{"url": "https://example.com/br", "title": "Digital 2026 Brazil", "official": False}]}}


def topic(key, name, category, score, measured=True):
    parent = "Tecnologia e games" if category.lower() == "jogos" else "Dinheiro e consumo"
    return {"key": key, "name": name, "category": {"key": category, "name": category.title(), "description": "d",
                                                   "parent": {"key": parent.lower(), "name": parent}},
            "hype": sub(score, measured), "why": f"porque {name}", "angle": f"ângulo {name}",
            "sources": [{"url": f"https://example.com/{key}", "title": name, "official": False}]}


TOPICS = {
    "country": [topic("gta-6", "Lançamento do GTA 6", "jogos", 90), topic("taxa-selic", "Taxa Selic", "financas", 60)],
    "TikTok": [topic("gta-6", "GTA 6 no TikTok", "Jogos", 95), topic("danca-x", "Dança X", "jogos", 70, False)],
    "YouTube": [topic("taxa-selic", "Selic", "finanças", 40)],
}


class FakeResearch:
    def __init__(self):
        self.calls = []
        self.scores = {}
        self.failing = set()

    def execute(self, system, user, output, web_search=None):
        self.calls.append((system, user, web_search))
        usage = ClaudeUsage("claude-haiku-5-5", 20000, 3000, 1000, web_searches=7)
        if output is TrendsOutput:
            network = next((key for key in TOPICS if f"Rede estudada: {key}." in user), "country")
            if network in self.failing:
                raise ClaudeCallFailed("sem tendências", ClaudeUsage("claude-haiku-5-5", 500, 0, 5), permanent=True)
            return StructuredResult(output.model_validate({"summary": "clima", "topics": TOPICS[network]}), usage,
                                    [WebSource(f"https://example.com/trends-{network}", "Tendências")])
        if output is CategoryValuesOutput:
            items = [{"key": key, "value": sub(score), "raw_values": [f"CPM {key}"], "sources": []}
                     for key, score in (("jogos", 45), ("financas", 90)) if f"- {key}:" in user]
            return StructuredResult(output.model_validate({"summary": "finanças paga mais", "items": items}), usage, [])
        if output is ValueComparisonOutput:
            if "value" in self.failing:
                raise ClaudeCallFailed("sem comparação", ClaudeUsage("claude-haiku-5-5", 500, 0, 5), permanent=True)
            items = [VALUES[key] for key in VALUES if f"- {key}:" in user]
            return StructuredResult(output.model_validate({"summary": "Alemanha paga mais.", "items": items}), usage,
                                    [WebSource("https://example.com/rpm", "RPM por país")])
        if output is CountryProfileOutput:
            key = next(key for key in PROFILES if f"- {key}:" in user)
            if key in self.failing:
                raise ClaudeCallFailed("sem resposta", ClaudeUsage("claude-haiku-5-5", 500, 0, 5), permanent=True)
            profile = {**PROFILES[key], "audience": sub(self.scores.get(key, PROFILES[key]["audience"]["score"]))}
            return StructuredResult(output.model_validate(profile), usage, [WebSource(f"https://example.com/{key}",
                                                                                      "Página")])
        result = {**RESULT, "items": [{**item, "monetization_score": self.scores.get(item["key"],
                                                                                     item["monetization_score"])}
                                      for item in RESULT["items"]]}
        return StructuredResult(output.model_validate(result), usage, [WebSource("https://example.com/a", "Página A")])


class FailingResearch:
    def execute(self, system, user, output, web_search=None):
        raise ClaudeCallFailed("chave recusada", ClaudeUsage("claude-opus-5-5", 10, 0, 5), permanent=True)


class FakeTrends:
    def __init__(self, fail=False):
        self.fail = fail

    def execute(self, country):
        if self.fail:
            raise httpx.ConnectError("fora do ar")
        return [SearchTrend("gta 6", "500+", "hoje", [NewsLink("GTA 6 ganha data", "https://example.com/gta", "J")])]


class FakeHeadlines:
    def execute(self, country):
        return [Headline("Copom mantém Selic", "https://example.com/selic", "G1", "hoje")]


class FakeWikipedia:
    def execute(self, country, today):
        return "2026-11-29", [WikipediaArticle("Copa Libertadores", "pt.wikipedia", 20800, "https://pt.wikipedia.org")]


class FakeYoutube:
    def execute(self, country, language):
        return [PopularVideo("Clipe novo", "Canal", "Música", 1500000, 30000, 900, "2026-11-29",
                             "https://www.youtube.com/watch?v=abc")]


@pytest.fixture
def research(monkeypatch):
    monkeypatch.setattr("app.services.studies.collect_trend_signals.wikipedia_top", lambda: FakeWikipedia())
    monkeypatch.setattr("app.services.studies.collect_trend_signals.popular_videos", lambda: FakeYoutube())
    monkeypatch.setattr("app.services.studies.collect_trend_signals.search_trends", lambda: FakeTrends())
    monkeypatch.setattr("app.services.studies.collect_trend_signals.news_headlines", lambda: FakeHeadlines())
    fake = FakeResearch()
    monkeypatch.setattr("app.services.studies.call_research.study_generator", lambda model, effort, batch=False: fake)
    return fake


def run_queue(session, database_url, tmp_path):
    while True:
        job = ClaimJob(session, "research").execute()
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
    assert all(item.updated_at == study.finished_at for item in study.items)
    tiktok = next(item for item in study.items if item.subject == "tiktok")
    assert tiktok.details["programs"][0]["name"] == "Creator Rewards" and tiktok.details["verified"]
    youtube = next(item for item in study.items if item.subject == "youtube")
    assert youtube.details["verified"] is False
    assert "não verificado" in client.get(f"/studies/{study.id}").text
    assert study.sources == [{"url": "https://example.com/a", "title": "Página A"}]
    assert "Escala" in study.prompt_text and "## Dinheiro primeiro" in study.prompt_text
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
    assert "desatualizado" not in page and f'href="/studies/{first.id}"' in page
    assert "network-logo-youtube" in page and "network-logo-kwai" in page
    assert f"atualizado em {first.finished_at.astimezone(ZoneInfo(settings().tz)):%d/%m/%Y}" in page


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
    assert ">atual</span>" not in page and ">anterior</span>" not in client.get(f"/studies/{first.id}").text


def test_only_one_study_per_view_at_a_time(session, research):
    parameters = ReadStudyParameters().execute(["web_searches"])
    RequestStudy(session).execute("networks", ["tiktok"], parameters)
    with pytest.raises(ValueError):
        RequestStudy(session).execute("networks", ["youtube"], parameters)


def test_failed_study_keeps_the_error_and_the_cost(client, session, database_url, monkeypatch, tmp_path):
    monkeypatch.setattr("app.services.studies.call_research.study_generator", lambda model, effort, batch=False: FailingResearch())
    client.post("/studies/networks", data=ALL)
    run_queue(session, database_url, tmp_path)

    study = session.query(Study).one()
    assert study.state == StudyState.FAILED and "chave recusada" in study.last_error
    assert session.query(LlmCall).one().study_id == study.id
    assert "falhou" in client.get(f"/studies/{study.id}").text


def test_unknown_view_is_not_found(client):
    assert client.get("/studies/planetas").status_code == 404


def test_countries_study_compares_value_once_and_profiles_each_country(client, session, database_url, research,
                                                                        tmp_path, monkeypatch):
    monkeypatch.setattr(studio_settings(), "creator_country", "BR")
    page = client.get("/studies/countries/new").text
    assert "[&#34;BR&#34;]" in page and "&#34;key&#34;: &#34;DE&#34;" in page
    assert "Buscas por país" in page and 'name="country_searches" min="1" max="15" value="4"' in page

    client.post("/studies/countries", data={"subjects": ["BR", "DE"], "comparison_searches": "3",
                                            "country_searches": "2", "web_pages": "1"})
    run_queue(session, database_url, tmp_path)

    study = session.query(Study).one()
    assert study.parameters == {"comparison_searches": 3, "country_searches": 2, "web_pages": 1}
    value_call, *profile_calls = research.calls
    assert "- BR: Brasil" in value_call[1] and "- DE: Alemanha" in value_call[1]
    assert value_call[2].max_uses == 3 and value_call[2].max_pages == 1
    assert len(profile_calls) == 2 and all(call[2].max_uses == 2 for call in profile_calls)
    assert session.query(LlmCall).filter(LlmCall.study_id == study.id).count() == 3

    germany = next(item for item in study.items if item.subject == "DE")
    assert germany.monetization_score == round((80 * 40 + 60 * 25 + 40 * 20 + 30 * 15) / 100)
    assert germany.details["subscores"]["value"]["measured"] and not germany.details["subscores"]["access"]["measured"]
    assert germany.details["networks"][0]["users"] == "23,7 milhões" and germany.details["verified"]
    assert {source["url"] for source in germany.sources} == {"https://example.com/de", "https://example.com/rpm"}
    page = client.get(f"/studies/{study.id}").text
    assert "Valor do público" in page and "medido" in page and "inferido" in page and "23,7 milhões" in page

    assert germany.details["posting_from"] == "BR"
    assert germany.details["posting"] == {
        "tiktok": {"reach": "parcial", "monetization": "não", "how": "o TikTok mostra os vídeos pela região da conta",
                   "source_url": "https://example.com/tt", "official": True, "measured": True},
        "youtube": {"reach": "sim", "monetization": "sim", "how": "o YouTube é global", "source_url": "",
                    "official": False, "measured": False}}
    brazil = next(item for item in study.items if item.subject == "BR")
    assert set(brazil.details["posting"]) == {"tiktok", "youtube", "instagram", "facebook", "kwai"}
    assert all(value["reach"] == "sim" for value in brazil.details["posting"].values())
    assert "alcance: parcial" in page and "ganho: não" in page and "região da conta" in page


def test_countries_keep_unselected_and_survive_failures(client, session, database_url, research, tmp_path):
    client.post("/studies/countries", data={"subjects": ["BR", "DE"]})
    run_queue(session, database_url, tmp_path)
    research.failing = {"DE", "value"}
    client.post("/studies/countries", data={"subjects": ["BR", "DE"]})
    run_queue(session, database_url, tmp_path)

    first, second = session.query(Study).order_by(Study.id).all()
    assert second.state == StudyState.DONE
    assert "DE: sem resposta" in second.last_error and "comparação de valor" in second.last_error
    assert {item.subject: item.measured_in_study_id for item in second.items} == {"DE": first.id, "BR": None}
    brazil = next(item for item in second.items if item.subject == "BR")
    assert "value" not in brazil.details["subscores"]
    assert brazil.monetization_score == round((90 * 25 + 50 * 20 + 100 * 15) / 60)
    assert "Parte do estudo falhou" in client.get(f"/studies/{second.id}").text

    research.failing = {"BR", "DE"}
    client.post("/studies/countries", data={"subjects": ["BR", "DE"]})
    run_queue(session, database_url, tmp_path)
    assert session.query(Study).order_by(Study.id.desc()).first().state == StudyState.FAILED


def test_topics_study_merges_country_and_networks_and_grows_the_category_base(client, session, database_url,
                                                                             research, tmp_path):
    page = client.get("/studies/topics/new").text
    assert 'name="country"' in page and "[], true)" in page and 'value="tiktok" checked' in page
    client.post("/studies/topics", data={"country": "BR", "subjects": ["tiktok", "youtube"]})
    run_queue(session, database_url, tmp_path)

    study = session.query(Study).one()
    assert study.state == StudyState.DONE and study.country == "BR"
    items = {item.subject: item for item in study.items}
    assert set(items) == {"gta-6", "taxa-selic", "danca-x"}
    assert items["gta-6"].hype_score == 90 and items["gta-6"].details["networks"]["tiktok"]["score"] == 95
    assert items["danca-x"].details["country_hype"] is None and items["danca-x"].hype_score == 70
    assert items["taxa-selic"].details["networks"]["youtube"]["score"] == 40
    assert items["taxa-selic"].monetization_score == 90 and items["gta-6"].monetization_score == 45
    assert {category.slug for category in session.query(Category)} == {"jogos", "financas", "tecnologia-e-games",
                                                                       "dinheiro-e-consumo"}
    assert session.query(Category).filter_by(slug="jogos").one().parent.name == "Tecnologia e games"
    assert items["gta-6"].category_id == items["danca-x"].category_id

    country_call = next(call[1] for call in research.calls if "Rede estudada" not in call[1]
                        and "País estudado" in call[1])
    assert "  - jogos: Jogos" not in country_call and "- nenhuma ainda" in country_call
    network_call = next(call[1] for call in research.calls if "Rede estudada: YouTube" in call[1])
    assert "- tecnologia-e-games: Tecnologia e games\n  - jogos: Jogos" in network_call
    assert "- gta 6 · 500+ buscas" in country_call and "Copom mantém Selic" in country_call
    assert "Copa Libertadores · 20800 visualizações" in country_call and "Vídeos mais populares" not in country_call
    youtube_call = next(call[1] for call in research.calls if "Rede estudada: YouTube." in call[1])
    assert "Clipe novo · Canal · Música · 1500000 visualizações" in youtube_call
    assert study.signals["wikipedia_day"] == "2026-11-29" and study.signals["youtube"][0]["views"] == 1500000
    assert study.signals["trends"][0]["title"] == "gta 6" and study.signals["headlines"][0]["source"] == "G1"
    assert any(source["title"] == "Google Trends · BR" for source in study.sources)
    network_call = next(call[1] for call in research.calls if "Rede estudada: TikTok." in call[1])
    assert "- gta-6: Lançamento do GTA 6" in network_call and "- jogos: Jogos" in network_call
    page = client.get("/studies/topics?country=BR").text
    assert "Buscas e notícias" in page and "TikTok" in page and "Ideia de corte" in page and "Jogos" in page
    assert "card-header-tabs" in page and "+ outro país" in page

    client.post("/studies/topics", data={"country": "BR", "subjects": ["tiktok"]})
    run_queue(session, database_url, tmp_path)
    assert session.query(Category).count() == 4
    latest = session.query(Study).order_by(Study.id.desc()).first()
    assert {item.subject for item in latest.items} == {"gta-6", "taxa-selic", "danca-x"}
    assert all(item.measured_in_study_id is None for item in latest.items)


def test_topics_need_a_country_and_survive_a_failing_network(client, session, database_url, research, tmp_path):
    assert client.post("/studies/topics", data={"country": "", "subjects": ["tiktok"]}).status_code == 422
    research.failing = {"TikTok"}
    client.post("/studies/topics", data={"country": "DE", "subjects": ["tiktok", "youtube"]})
    run_queue(session, database_url, tmp_path)

    study = session.query(Study).one()
    assert study.state == StudyState.DONE and "TikTok: sem tendências" in study.last_error
    assert {item.subject for item in study.items} == {"gta-6", "taxa-selic"}
    page = client.get("/studies/topics").text
    assert "Alemanha" in page


def test_topics_go_on_when_the_trends_feed_is_down(client, session, database_url, research, monkeypatch, tmp_path):
    monkeypatch.setattr("app.services.studies.collect_trend_signals.search_trends", lambda: FakeTrends(fail=True))
    client.post("/studies/topics", data={"country": "BR", "subjects": ["youtube"]})
    run_queue(session, database_url, tmp_path)

    study = session.query(Study).one()
    assert study.state == StudyState.DONE and "Google Trends: fora do ar" in study.last_error
    assert study.signals["headlines"] and not study.signals["trends"]


def done_study(session, view, items, country=None, subjects=()):
    study = Study(view=view, country=country, state=StudyState.DONE, subjects=list(subjects),
                  finished_at=datetime.now(UTC))
    study.items = items
    session.add(study)
    session.flush()
    return study


def test_categories_rank_country_and_network_combinations_from_current_studies(client, session):
    games = Category(slug="games", name="Games", description="jogos eletrônicos")
    music = Category(slug="musica", name="Música")
    session.add_all([games, music])
    session.flush()
    done_study(session, "networks", [
        StudyItem(subject="tiktok", label="TikTok", monetization_score=80, monetization_level="bombando"),
        StudyItem(subject="youtube", label="YouTube", monetization_score=40, monetization_level="medio")])
    done_study(session, "countries", [
        StudyItem(subject="BR", label="Brasil", monetization_score=60, monetization_level="alto",
                  details={"posting": {"tiktok": {"reach": "sim", "monetization": "parcial"},
                                       "youtube": {"reach": "sim", "monetization": "sim"}}}),
        StudyItem(subject="US", label="Estados Unidos", monetization_score=90, monetization_level="bombando",
                  details={"posting": {"tiktok": {"reach": "não", "monetization": "não"}}})])
    value = {"score": 20, "level": "baixo", "evidence": "CPM baixo", "measured": True}
    done_study(session, "topics", [
        StudyItem(subject="gta-6", label="GTA 6", category_id=games.id, monetization_score=20,
                  monetization_level="baixo", hype_score=90, hype_level="bombando",
                  details={"value": value, "networks": {"tiktok": {"score": 90}, "youtube": {"score": 50}}}),
        StudyItem(subject="selic", label="Selic", monetization_score=0, monetization_level="baixo",
                  details={"networks": {}})], country="BR", subjects=["tiktok", "youtube"])
    done_study(session, "topics", [
        StudyItem(subject="lol", label="LoL", category_id=games.id, monetization_score=20, monetization_level="baixo",
                  details={"value": value, "networks": {"tiktok": {"score": 70}}})], country="DE",
               subjects=["tiktok"])
    done_study(session, "topics", [
        StudyItem(subject="nba", label="NBA", category_id=games.id, monetization_score=20, monetization_level="baixo",
                  details={"value": value, "networks": {"tiktok": {"score": 99}}})], country="US",
               subjects=["tiktok"])
    session.commit()

    from app.services.categories import RankCategoryCombinations
    overviews = {overview.category.slug: overview for overview in RankCategoryCombinations(session).execute()}
    combos = overviews["games"].combinations
    assert [(combo.country, combo.network) for combo in combos] == [("BR", "tiktok"), ("DE", "tiktok"),
                                                                    ("BR", "youtube")]
    assert combos[0].score == round((20 * 40 + 80 * 30 + 60 * 20 + 90 * 10) / 100) and combos[0].money_cap is None
    assert combos[1].missing == ["Potencial do país"]
    assert combos[1].score == round((20 * 40 + 80 * 30 + 70 * 10) / 80)
    assert overviews["games"].topics == 3 and overviews["games"].studies == 3
    assert overviews["games"].blocked == ["US · TikTok"] and combos[1].posting is None
    assert overviews["musica"].combinations == []

    page = client.get("/studies/categories").text
    assert "Games" in page and "Melhores combinações" in page and "Sem estudo: potencial do país" in page
    assert "Música" in page and "Sem combinações" in page
    assert "Postar daqui: alcance sim, ganho parcial" in page and "não pesquisado no estudo de Países" in page
    assert "Fora do ranking" in page and "US · TikTok" in page


def test_topics_form_starts_empty_and_suggests_countries_without_topics(client, session):
    done_study(session, "countries", [
        StudyItem(subject="BR", label="Brasil", monetization_score=60, monetization_level="alto"),
        StudyItem(subject="DE", label="Alemanha", monetization_score=80, monetization_level="bombando"),
        StudyItem(subject="PT", label="Portugal", monetization_score=40, monetization_level="medio")])
    done_study(session, "topics", [], country="BR", subjects=["tiktok"])
    session.commit()
    from app.services.studies import SuggestTopicCountries
    assert SuggestTopicCountries(session).execute() == ["DE", "PT"]
    page = client.get("/studies/topics/new").text
    assert "Sugestões rápidas" in page and page.index("Alemanha</button>") < page.index("Portugal</button>")
    assert "Brasil</button>" not in page and "[], true" in page.replace("&#34;", '"')
    assert "[&#34;PT&#34;]" in client.get("/studies/topics/new?country=PT").text


def test_parent_categories_group_subcategories_and_stay_out_of_the_niche_list(client, session):
    sports = Category(slug="esportes", name="Esportes")
    session.add(sports)
    session.flush()
    session.add_all([Category(slug="futebol", name="Futebol", parent_id=sports.id), Category(slug="humor", name="Humor")])
    session.commit()

    from app.services.categories import ListCategories, RankCategoryCombinations
    assert [category.slug for category in ListCategories(session).execute()] == ["futebol", "humor"]
    assert {overview.category.slug for overview in RankCategoryCombinations(session).execute()} == {"futebol", "humor"}
    assert session.query(Category).filter_by(slug="futebol").one().parent.name == "Esportes"

    page = client.get("/studies/categories").text
    assert '<details class="card mb-4 category-group">' in page
    assert page.index(">Esportes</h3>") < page.index(">Futebol</h4>") < page.index(">Sem categoria</h3>")
    assert page.index(">Sem categoria</h3>") < page.index(">Humor</h4>") and "1 subcategoria<" in page


def test_a_new_subcategory_joins_an_existing_category_but_never_turns_a_niche_into_a_category(session):
    from app.services.categories import ResolveCategory
    sports = Category(slug="esportes", name="Esportes")
    session.add(sports)
    session.flush()
    session.add(Category(slug="futebol", name="Futebol", parent_id=sports.id))
    session.flush()

    nfl = ResolveCategory(session).execute("futebol-americano", "Futebol americano", "d", None, "esportes", "Esportes")
    assert nfl.parent_id == sports.id
    tennis = ResolveCategory(session).execute("tenis", "Tênis", "d", None, "futebol", "Futebol")
    assert tennis.parent_id is None
    moved = ResolveCategory(session).execute("futebol", "Futebol", "d", None, "lazer", "Lazer")
    assert moved.parent_id == sports.id and session.query(Category).filter_by(slug="lazer").count() == 0
