from copy import copy
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import Category, Study, StudyItem, StudyState, StudyView
from app.services.categories.list_categories import ListCategories
from app.services.studies.current_study import CurrentStudy
from app.services.studies.list_study_countries import ListStudyCountries
from app.services.studies.study_options import ListStudyOptions
from app.services.studies.study_prompt import LoadStudyPrompt

PARTS = {"value": "Valor da subcategoria", "country": "Potencial do país", "network": "Monetização da rede",
         "hype": "Em alta"}
MONEY_PARTS = ("value", "network")


@dataclass
class Part:
    label: str
    score: int | None
    study_id: int | None = None
    weight: int = 0


@dataclass
class Combination:
    country: str
    network: str
    network_label: str
    score: int
    level: str
    parts: dict[str, Part]
    posting: dict | None = None
    money_cap: int | None = None

    @property
    def missing(self) -> list[str]:
        return [part.label for part in self.parts.values() if part.score is None]


@dataclass
class CategoryOverview:
    category: Category
    topics: int
    studies: int
    value: dict | None = None
    value_country: str = ""
    value_study_id: int | None = None
    combinations: list[Combination] = field(default_factory=list)
    blocked: list[str] = field(default_factory=list)

    @property
    def best(self) -> int:
        return self.combinations[0].score if self.combinations else -1


@dataclass
class Evidence:
    study: Study
    country: str
    networks: list[str]
    value: dict | None
    hypes: dict[str, int]
    potential: dict | None = None
    posting: dict = field(default_factory=dict)
    monetization: dict = field(default_factory=dict)

    @property
    def order(self) -> tuple:
        return self.study.finished_at or datetime.min.replace(tzinfo=UTC), self.study.id


class RankCategoryCombinations:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> list[CategoryOverview]:
        prompt = LoadStudyPrompt().execute("categories")
        weights = {name: int(weight) for name, weight in prompt.weights.items()}
        countries = CurrentStudy(self.session).execute(StudyView.COUNTRIES)
        networks = CurrentStudy(self.session).execute(StudyView.NETWORKS)
        topic_studies = [study for code in ListStudyCountries(self.session).execute(StudyView.TOPICS)
                         if (study := CurrentStudy(self.session).execute(StudyView.TOPICS, code)) is not None]
        niche_items = self._niche_items()
        options = ListStudyOptions(self.session).execute(StudyView.TOPICS).options
        labels = {option.key: option.label for option in options}
        counts = self._counts()
        overviews = []
        for category in ListCategories(self.session).execute():
            topics, studies = counts.get(category.id, (0, 0))
            overview = CategoryOverview(category=category, topics=topics, studies=studies)
            for evidence in self._evidences(category, topic_studies, niche_items):
                if evidence.value and (overview.value_study_id is None or evidence.study.id > overview.value_study_id):
                    overview.value, overview.value_country = evidence.value, evidence.country
                    overview.value_study_id = evidence.study.id
                overview.combinations += self._combinations(evidence, countries, networks, weights, labels,
                                                            prompt.scale, prompt.money_margin, overview)
            overview.combinations.sort(key=lambda combination: -combination.score)
            overview.combinations = overview.combinations[:prompt.top or 5]
            overviews.append(overview)
        return sorted(overviews, key=lambda overview: (-overview.best, overview.category.name))

    def _counts(self) -> dict[int, tuple[int, int]]:
        rows = self.session.execute(
            select(StudyItem.category_id, func.count(StudyItem.id), func.count(func.distinct(StudyItem.study_id)))
            .where(StudyItem.category_id.is_not(None)).group_by(StudyItem.category_id))
        return {category_id: (topics, studies) for category_id, topics, studies in rows}

    def _niche_items(self) -> dict[tuple[int, str], StudyItem]:
        items = self.session.scalars(
            select(StudyItem).join(StudyItem.study)
            .where(Study.view == StudyView.NICHE, Study.state == StudyState.DONE, StudyItem.category_id.is_not(None))
            .options(selectinload(StudyItem.study))
            .order_by(Study.finished_at.desc(), Study.id.desc()))
        latest: dict[tuple[int, str], StudyItem] = {}
        for item in items:
            latest.setdefault((item.category_id, item.subject), item)
        return latest

    def _evidences(self, category: Category, topic_studies: list[Study],
                   niche_items: dict[tuple[int, str], StudyItem]) -> list[Evidence]:
        latest: dict[str, Evidence] = {}
        for study in topic_studies:
            items = [item for item in study.items if item.category_id == category.id]
            if not items:
                continue
            values = [item.details.get("value") for item in items if item.details.get("value")]
            hypes = {network: max(item.details.get("networks", {}).get(network, {}).get("score", 0) for item in items)
                     for network in study.subjects}
            latest[study.country] = Evidence(study=study, country=study.country, networks=study.subjects,
                                             value=max(values, key=lambda sub: sub["score"]) if values else None,
                                             hypes=hypes)
        for (category_id, country), item in niche_items.items():
            if category_id != category.id:
                continue
            details = item.details
            evidence = Evidence(study=item.study, country=country, networks=item.study.subjects,
                                value=details.get("value"),
                                hypes={network: details.get("networks", {}).get(network, {}).get("score", 0)
                                       for network in item.study.subjects},
                                potential=details.get("country_potential"), posting=details.get("posting") or {},
                                monetization=details.get("network_monetization") or {})
            if country not in latest or evidence.order > latest[country].order:
                latest[country] = evidence
        return list(latest.values())

    def _combinations(self, evidence: Evidence, countries: Study | None, networks: Study | None, weights: dict,
                      labels: dict, scale, money_margin: int, overview: CategoryOverview) -> list[Combination]:
        country_item = self._item(countries, evidence.country)
        if country_item:
            country_part = Part(PARTS["country"], country_item.monetization_score, countries.id)
        elif evidence.potential:
            country_part = Part(PARTS["country"], evidence.potential["score"], evidence.study.id)
        else:
            country_part = Part(PARTS["country"], None)
        postings = (country_item.details.get("posting") if country_item else None) or evidence.posting
        combinations = []
        for network in evidence.networks:
            posting = postings.get(network) if postings else None
            if posting and "não" in (posting["reach"], posting["monetization"]):
                overview.blocked.append(f"{evidence.country} · {labels.get(network, network)}")
                continue
            network_item = self._item(networks, network)
            if network_item:
                network_part = Part(PARTS["network"], network_item.monetization_score, networks.id)
            elif network in evidence.monetization:
                network_part = Part(PARTS["network"], evidence.monetization[network]["score"], evidence.study.id)
            else:
                network_part = Part(PARTS["network"], None)
            parts = {
                "value": Part(PARTS["value"], evidence.value["score"] if evidence.value else None, evidence.study.id),
                "country": copy(country_part), "network": network_part,
                "hype": Part(PARTS["hype"], evidence.hypes.get(network, 0), evidence.study.id)}
            for name, part in parts.items():
                part.weight = weights.get(name, 0)
            known = [part for part in parts.values() if part.score is not None and part.weight]
            total = sum(part.weight for part in known) or 1
            score = round(sum(part.score * part.weight for part in known) / total)
            money = [parts[name].score for name in MONEY_PARTS if parts[name].score is not None]
            cap = round(sum(money) / len(money)) + money_margin if money else None
            capped = cap if cap is not None and score > cap else None
            score = capped if capped is not None else score
            combinations.append(Combination(country=evidence.country, network=network,
                                            network_label=labels.get(network, network), score=score,
                                            level=scale.level_for(score), parts=parts, posting=posting,
                                            money_cap=capped))
        return combinations

    def _item(self, study: Study | None, subject: str) -> StudyItem | None:
        if study is None:
            return None
        return next((item for item in study.items if item.subject == subject), None)
