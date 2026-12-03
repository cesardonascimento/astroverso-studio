from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Category, Study, StudyItem, StudyView
from app.services.categories.list_categories import ListCategories
from app.services.studies.current_study import CurrentStudy
from app.services.studies.list_study_countries import ListStudyCountries
from app.services.studies.study_options import ListStudyOptions
from app.services.studies.study_prompt import LoadStudyPrompt

PARTS = {"value": "Valor da subcategoria", "country": "Potencial do país", "network": "Monetização da rede",
         "hype": "Em alta"}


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
        options = ListStudyOptions(self.session).execute(StudyView.TOPICS).options
        labels = {option.key: option.label for option in options}
        counts = self._counts()
        overviews = []
        for category in ListCategories(self.session).execute():
            topics, studies = counts.get(category.id, (0, 0))
            overview = CategoryOverview(category=category, topics=topics, studies=studies)
            for study in topic_studies:
                overview.combinations += self._combinations(category, study, countries, networks, weights, labels,
                                                            prompt.scale, overview)
            overview.combinations.sort(key=lambda combination: -combination.score)
            overview.combinations = overview.combinations[:prompt.top or 5]
            overviews.append(overview)
        return sorted(overviews, key=lambda overview: (-overview.best, overview.category.name))

    def _counts(self) -> dict[int, tuple[int, int]]:
        rows = self.session.execute(
            select(StudyItem.category_id, func.count(StudyItem.id), func.count(func.distinct(StudyItem.study_id)))
            .where(StudyItem.category_id.is_not(None)).group_by(StudyItem.category_id))
        return {category_id: (topics, studies) for category_id, topics, studies in rows}

    def _combinations(self, category: Category, study: Study, countries: Study | None, networks: Study | None,
                      weights: dict, labels: dict, scale, overview: CategoryOverview) -> list[Combination]:
        items = [item for item in study.items if item.category_id == category.id]
        if not items:
            return []
        values = [item.details.get("value") for item in items if item.details.get("value")]
        value = max(values, key=lambda sub: sub["score"]) if values else None
        if value and (overview.value_study_id is None or study.id > overview.value_study_id):
            overview.value, overview.value_country, overview.value_study_id = value, study.country, study.id
        country_item = self._item(countries, study.country)
        combinations = []
        for network in study.subjects:
            posting = (country_item.details.get("posting") or {}).get(network) if country_item else None
            if posting and "não" in (posting["reach"], posting["monetization"]):
                overview.blocked.append(f"{study.country} · {labels.get(network, network)}")
                continue
            hypes = [item.details.get("networks", {}).get(network, {}).get("score", 0) for item in items]
            network_item = self._item(networks, network)
            parts = {
                "value": Part(PARTS["value"], value["score"] if value else None, study.id),
                "country": Part(PARTS["country"], country_item.monetization_score if country_item else None,
                                countries.id if country_item else None),
                "network": Part(PARTS["network"], network_item.monetization_score if network_item else None,
                                networks.id if network_item else None),
                "hype": Part(PARTS["hype"], max(hypes), study.id)}
            for name, part in parts.items():
                part.weight = weights.get(name, 0)
            known = [part for part in parts.values() if part.score is not None and part.weight]
            total = sum(part.weight for part in known) or 1
            score = round(sum(part.score * part.weight for part in known) / total)
            combinations.append(Combination(country=study.country, network=network,
                                            network_label=labels.get(network, network), score=score,
                                            level=scale.level_for(score), parts=parts, posting=posting))
        return combinations

    def _item(self, study: Study | None, subject: str) -> StudyItem | None:
        if study is None:
            return None
        return next((item for item in study.items if item.subject == subject), None)
