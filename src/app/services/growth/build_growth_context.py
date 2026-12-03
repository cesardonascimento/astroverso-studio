from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.services.settings import studio_settings
from app.lib.countries import ListCountries
from app.models import Study, StudyView
from app.services.accounts import ListAccounts
from app.services.catalog import ListNetworks
from app.services.categories import ListCategories, RankCategoryCombinations
from app.services.growth.growth_guide import LoadGrowthGuide
from app.services.studies import CurrentStudy, ListStudyCountries

VIEW_NAMES = {StudyView.NETWORKS: "Redes", StudyView.COUNTRIES: "Países", StudyView.TOPICS: "Assuntos"}


@dataclass
class GrowthContext:
    data: dict
    warnings: list[str] = field(default_factory=list)


class BuildGrowthContext:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> GrowthContext:
        guide = LoadGrowthGuide().execute()
        countries = {country.code: country.name for country in ListCountries().execute()}
        networks = CurrentStudy(self.session).execute(StudyView.NETWORKS)
        country_study = CurrentStudy(self.session).execute(StudyView.COUNTRIES)
        topic_studies = [study for code in ListStudyCountries(self.session).execute(StudyView.TOPICS)
                         if (study := CurrentStudy(self.session).execute(StudyView.TOPICS, code)) is not None]
        warnings = self._warnings(guide.stale_days, networks, country_study, topic_studies, countries)
        config = studio_settings()
        data = {
            "date": datetime.now(UTC).date().isoformat(),
            "creator_country": {"code": config.creator_country,
                                "name": countries.get(config.creator_country, config.creator_country)},
            "studies": {"networks": self._reference(networks), "countries": self._reference(country_study),
                        "topics": {study.country: self._reference(study) for study in topic_studies}},
            "networks": self._networks(networks),
            "countries": self._countries(country_study),
            "combinations": self._combinations(guide.top_combinations),
            "topics": {study.country: self._topics(study, guide.topics_per_country) for study in topic_studies},
            "categories": [{"key": category.slug, "name": category.name,
                            "group": category.parent.name if category.parent else ""}
                           for category in ListCategories(self.session).execute()],
            "accounts": self._accounts(),
            "catalog": [{"network": network.id, "name": network.name,
                         "duration": f"{network.min_duration_s}-{network.max_duration_s} s",
                         "strategies": [{"name": strategy.name, "description": strategy.description}
                                        for strategy in network.strategies]}
                        for network in ListNetworks().execute()],
        }
        return GrowthContext(data=data, warnings=warnings)

    def _reference(self, study: Study | None) -> dict | None:
        if study is None:
            return None
        return {"id": study.id, "finished_at": study.finished_at.isoformat() if study.finished_at else None}

    def _warnings(self, stale_days: dict[str, int], networks: Study | None, countries: Study | None,
                  topics: list[Study], names: dict[str, str]) -> list[str]:
        warnings = []
        for view, study in ((StudyView.NETWORKS, networks), (StudyView.COUNTRIES, countries)):
            if study is None:
                warnings.append(f"Falta o estudo de {VIEW_NAMES[view]}.")
            elif (age := self._age(study)) > stale_days.get(view, 9999):
                warnings.append(f"O estudo de {VIEW_NAMES[view]} tem {age} dias.")
        if not topics:
            warnings.append("Falta um estudo de Assuntos.")
        for study in topics:
            if (age := self._age(study)) > stale_days.get(StudyView.TOPICS, 9999):
                warnings.append(f"O estudo de Assuntos de {names.get(study.country, study.country)} tem {age} dias.")
        return warnings

    def _age(self, study: Study) -> int:
        return (datetime.now(UTC) - study.finished_at).days if study.finished_at else 0

    def _networks(self, study: Study | None) -> list[dict]:
        if study is None:
            return []
        return [{"key": item.subject, "name": item.label, "score": item.monetization_score,
                 "level": item.monetization_level, "verified": item.details.get("verified", False),
                 "rationale": item.rationale, "trend": item.details.get("trend", ""),
                 "programs": item.details.get("programs", []),
                 "measured_in": item.measured_in_study_id or study.id}
                for item in study.items]

    def _countries(self, study: Study | None) -> list[dict]:
        if study is None:
            return []
        return [{"code": item.subject, "name": item.label, "score": item.monetization_score,
                 "level": item.monetization_level, "rationale": item.rationale,
                 "language": item.details.get("language", ""),
                 "posting_from_creator_country": item.details.get("posting"),
                 "subscores": {name: {"score": sub["score"], "measured": sub["measured"]}
                               for name, sub in item.details.get("subscores", {}).items()},
                 "measured_in": item.measured_in_study_id or study.id}
                for item in study.items]

    def _combinations(self, top: int) -> list[dict]:
        combinations = [
            {"category": overview.category.slug, "category_name": overview.category.name,
             "category_group": overview.category.parent.name if overview.category.parent else "",
             "country": combination.country, "network": combination.network, "score": combination.score,
             "level": combination.level, "posting": combination.posting,
             "parts": {name: part.score for name, part in combination.parts.items()}}
            for overview in RankCategoryCombinations(self.session).execute()
            for combination in overview.combinations]
        return sorted(combinations, key=lambda combination: -combination["score"])[:top]

    def _topics(self, study: Study, limit: int) -> list[dict]:
        return [{"label": item.label, "category": item.category, "hype": item.hype_score,
                 "value": item.monetization_score,
                 "networks": {network: hype["score"] for network, hype in item.details.get("networks", {}).items()}}
                for item in study.items[:limit]]

    def _accounts(self) -> list[dict]:
        accounts = []
        for account in ListAccounts(self.session).execute():
            latest = account.metrics[0] if account.metrics else None
            accounts.append({
                "id": account.id, "network": account.network, "name": account.name, "handle": account.handle,
                "markets": list(account.markets), "notes": account.notes,
                "followers": latest.followers if latest else None, "views_30d": latest.views_30d if latest else None,
                "measured_at": latest.measured_at.date().isoformat() if latest else None,
                "measurements": len(account.metrics)})
        return accounts
