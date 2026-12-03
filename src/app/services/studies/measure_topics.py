from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.ai.claude import ClaudeCallFailed, WebSearch
from app.lib.countries import ListCountries
from app.models import Study, StudyItem
from app.services.categories.category_slug import category_slug
from app.services.categories.list_categories import ListCategories
from app.services.categories.resolve_category import ResolveCategory
from app.services.studies.call_research import CallResearch
from app.services.studies.collect_trend_signals import (TRENDS_PAGE, YOUTUBE_PAGE, CollectTrendSignals,
                                                        TrendSignals)
from app.services.studies.measurement import Measurement, clamp
from app.services.studies.study_context import DescribeStudyBasics
from app.services.studies.study_options import ListStudyOptions
from app.services.studies.study_outputs import CategoryValuesOutput, SubScoreOutput, TopicOutput, TrendsOutput
from app.services.studies.study_prompt import LoadStudyPrompt, Scale


@dataclass
class FoundTopic:
    key: str
    name: str
    category_key: str
    why: str
    angle: str
    country_hype: SubScoreOutput | None = None
    network_hype: dict[str, SubScoreOutput] = field(default_factory=dict)
    sources: dict[str, dict] = field(default_factory=dict)


class MeasureTopics:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, study: Study) -> Measurement:
        country_prompt = LoadStudyPrompt().execute(study.view)
        network_prompt = LoadStudyPrompt().execute("topics_network")
        value_prompt = LoadStudyPrompt().execute("topics_value")
        scale = f"\n\n## Escala\n{country_prompt.scale.text}"
        systems = {"country": country_prompt.text + scale, "network": network_prompt.text + scale,
                   "value": value_prompt.text + scale}
        measurement = Measurement(prompt_text=f"# Em alta no país\n\n{systems['country']}\n\n"
                                              f"# Em alta em cada rede\n\n{systems['network']}\n\n"
                                              f"# Valor das categorias\n\n{systems['value']}")
        topics: dict[str, FoundTopic] = {}
        categories: dict[str, object] = {}
        signals = CollectTrendSignals().execute(study.country)
        study.signals = signals.as_record()
        measurement.failures += signals.errors
        self._country_trends(study, systems["country"], signals, topics, categories, measurement)
        labels = {option.key: option.label for option in ListStudyOptions(self.session).execute(study.view).options}
        for network in study.subjects:
            self._network_trends(study, systems["network"], network, labels.get(network, network), signals, topics,
                                 categories, measurement)
        values = self._category_values(study, systems["value"], categories, measurement)
        measurement.items = [self._item(country_prompt.scale, topic, categories, values, labels)
                             for topic in topics.values()]
        return measurement

    def _header(self, study: Study, searches: int) -> list[str]:
        countries = {country.code: country.name for country in ListCountries().execute()}
        existing = self._existing_categories()
        return [*DescribeStudyBasics().execute(searches, study.parameters["web_pages"]),
                f"País estudado: {countries.get(study.country, study.country)} ({study.country}).",
                f"Traga até {study.parameters['topic_count']} assuntos.",
                "Categorias e subcategorias que já existem (identificador: nome). Reaproveite uma subcategoria "
                "quando o assunto couber nela, e a categoria dela:",
                existing or "- nenhuma ainda"]

    def _existing_categories(self) -> str:
        groups: dict[str, list[str]] = {}
        for category in ListCategories(self.session).execute():
            parent = f"- {category.parent.slug}: {category.parent.name}" if category.parent else "- sem categoria"
            groups.setdefault(parent, []).append(f"  - {category.slug}: {category.name}")
        return "\n".join(line for parent in sorted(groups) for line in [parent, *groups[parent]])

    def _country_trends(self, study: Study, system: str, signals: TrendSignals, topics: dict, categories: dict,
                        measurement: Measurement) -> None:
        searches = study.parameters["trend_searches"]
        if signals.trends:
            url = TRENDS_PAGE.format(country=study.country)
            measurement.sources[url] = {"url": url, "title": f"Google Trends · {study.country}"}
        user = "\n".join([*self._header(study, searches), "", signals.as_text()])
        try:
            result = CallResearch(self.session).execute(
                study, "study.topics.country", system, user, TrendsOutput,
                WebSearch(searches, max_pages=study.parameters["web_pages"]))
        except ClaudeCallFailed as error:
            measurement.failures.append(f"em alta no país: {error}")
            return
        measurement.summaries.append(result.value.summary)
        measurement.add_sources(result.sources)
        for found in result.value.topics:
            self._merge(study, found, topics, categories).country_hype = found.hype

    def _network_trends(self, study: Study, system: str, network: str, label: str, signals: TrendSignals,
                        topics: dict, categories: dict, measurement: Measurement) -> None:
        searches = study.parameters["network_trend_searches"]
        known = "\n".join(f"- {topic.key}: {topic.name}" for topic in topics.values())
        network_data = signals.youtube_text() if network == "youtube" else ""
        if network_data:
            url = YOUTUBE_PAGE.format(country=study.country)
            measurement.sources[url] = {"url": url, "title": f"YouTube em alta · {study.country}"}
        user = "\n".join([*self._header(study, searches), f"Rede estudada: {label}.",
                          "Assuntos já achados no país (identificador: nome). Use o mesmo identificador quando for "
                          "o mesmo assunto:", known or "- nenhum", "", network_data])
        try:
            result = CallResearch(self.session).execute(
                study, f"study.topics.{network}", system, user, TrendsOutput,
                WebSearch(searches, max_pages=study.parameters["web_pages"]))
        except ClaudeCallFailed as error:
            measurement.failures.append(f"{label}: {error}")
            return
        measurement.add_sources(result.sources)
        for found in result.value.topics:
            self._merge(study, found, topics, categories).network_hype[network] = found.hype

    def _merge(self, study: Study, found: TopicOutput, topics: dict, categories: dict) -> FoundTopic:
        key = category_slug(found.key) or category_slug(found.name)
        category = ResolveCategory(self.session).execute(found.category.key, found.category.name,
                                                         found.category.description, study.id,
                                                         found.category.parent.key, found.category.parent.name)
        categories[category.slug] = category
        topic = topics.get(key)
        if topic is None:
            topic = topics[key] = FoundTopic(key=key, name=found.name, category_key=category.slug, why=found.why,
                                             angle=found.angle)
        topic.sources.update({source.url: source.model_dump() for source in found.sources})
        return topic

    def _category_values(self, study: Study, system: str, categories: dict, measurement: Measurement) -> dict:
        if not categories:
            return {}
        searches = study.parameters["category_searches"]
        listed = "\n".join(f"- {slug}: {category.name}" for slug, category in categories.items())
        user = "\n".join([*DescribeStudyBasics().execute(searches, study.parameters["web_pages"]),
                          f"País do público: {study.country}.",
                          "Dê o valor destas categorias (identificador: nome), com o identificador exato:", listed])
        try:
            result = CallResearch(self.session).execute(study, "study.topics.value", system, user,
                                                        CategoryValuesOutput,
                                                        WebSearch(searches, max_pages=study.parameters["web_pages"]))
        except ClaudeCallFailed as error:
            measurement.failures.append(f"valor das categorias: {error}")
            return {}
        measurement.summaries.append(result.value.summary)
        measurement.add_sources(result.sources)
        return {category_slug(item.key): item for item in result.value.items}

    def _item(self, scale: Scale, topic: FoundTopic, categories: dict, values: dict, labels: dict) -> StudyItem:
        category = categories[topic.category_key]
        value = values.get(topic.category_key)
        hypes = [hype for hype in [topic.country_hype, *topic.network_hype.values()] if hype is not None]
        hype_score = clamp(topic.country_hype.score if topic.country_hype else max(hype.score for hype in hypes))
        value_score = clamp(value.value.score) if value else 0
        sources = list(topic.sources.values()) + ([source.model_dump() for source in value.sources] if value else [])
        details = {
            "category": {"key": category.slug, "name": category.name},
            "country_hype": self._sub(scale, topic.country_hype) if topic.country_hype else None,
            "networks": {network: {**self._sub(scale, hype), "network": labels.get(network, network)}
                         for network, hype in topic.network_hype.items()},
            "value": self._sub(scale, value.value) if value else None,
            "raw_values": value.raw_values if value else [], "angle": topic.angle,
            "verified": any(hype.measured for hype in hypes) and bool(sources)}
        return StudyItem(subject=topic.key, label=topic.name, category=category.slug, category_id=category.id,
                         hype_score=hype_score, hype_level=scale.level_for(hype_score),
                         monetization_score=value_score, monetization_level=scale.level_for(value_score),
                         rationale=topic.why, details=details, sources=sources)

    def _sub(self, scale: Scale, sub: SubScoreOutput) -> dict:
        score = clamp(sub.score)
        return {"score": score, "level": scale.level_for(score), "evidence": sub.evidence, "measured": sub.measured}
