from sqlalchemy.orm import Session

from app.ai.claude import ClaudeCallFailed, WebSearch
from app.lib.countries import ListCountries
from app.models import Category, Study, StudyItem
from app.services.settings import studio_settings
from app.services.categories.describe_category_tree import DescribeCategoryTree
from app.services.categories.list_categories import ListCategories
from app.services.categories.resolve_category import ResolveCategory
from app.services.studies.call_research import CallResearch
from app.services.studies.collect_niche_signals import CollectNicheSignals
from app.services.studies.measurement import Measurement, clamp
from app.services.studies.study_context import DescribeStudyBasics
from app.services.studies.study_options import ListStudyOptions, subject_key
from app.services.studies.read_posting import ReadPosting
from app.services.studies.study_outputs import (NicheCandidateOutput, NicheCountriesOutput, NicheCountryOutput,
                                                NicheIdentityOutput, SubScoreOutput)
from app.services.studies.study_prompt import LoadStudyPrompt, Scale


class MeasureNiche:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, study: Study) -> Measurement:
        prompt = LoadStudyPrompt().execute(study.view)
        identify = LoadStudyPrompt().execute("niche_identify")
        choose = LoadStudyPrompt().execute("niche_countries")
        system = f"{prompt.text}\n\n## Escala\n{prompt.scale.text}"
        auto = bool(study.parameters.get("auto"))
        measurement = Measurement(prompt_text="\n\n".join(
            [f"# Identificar o nicho\n\n{identify.text}",
             *([f"# Escolher os países\n\n{choose.text}"] if auto else []), f"# Nicho em cada país\n\n{system}"]))
        names = {country.code: country.name for country in ListCountries().execute()}
        identity = self._identify(study, identify.text, [] if auto else study.parameters["countries"], measurement)
        if identity is None:
            return measurement
        category, terms = identity
        study.parameters = {**study.parameters, "category": category.slug}
        if auto:
            chosen = self._choose(study, choose.text, category, names, measurement)
            if not chosen:
                return measurement
            terms = {country: candidate.term for country, candidate in chosen.items()}
            study.parameters = {**study.parameters, "countries": list(chosen),
                                "choice": {country: candidate.why for country, candidate in chosen.items()}}
        countries = study.parameters["countries"]
        labels = {option.key: option.label for option in ListStudyOptions(self.session).execute(study.view).options}
        records = {}
        for country in countries:
            signals = CollectNicheSignals().execute(terms.get(country) or category.name, country)
            records[country] = signals.as_record()
            measurement.failures += signals.errors
            item = self._country(study, system, category, country, names.get(country, country), signals.as_text(),
                                 labels, prompt.scale, measurement)
            if item is not None:
                measurement.items.append(item)
        study.signals = {"countries": records}
        return measurement

    def _identify(self, study: Study, system: str, countries: list[str],
                  measurement: Measurement) -> tuple[Category, dict[str, str]] | None:
        user = "\n".join([f"Nicho digitado: {study.parameters['niche']}",
                          f"Países: {', '.join(countries)}.",
                          "Base de categorias e subcategorias (identificador: nome):",
                          DescribeCategoryTree(self.session).execute() or "- nenhuma ainda"])
        try:
            result = CallResearch(self.session).execute(study, "study.niche.identify", system, user,
                                                        NicheIdentityOutput, None)
        except ClaudeCallFailed as error:
            measurement.failures.append(f"identificar o nicho: {error}")
            return None
        identity = result.value
        if not identity.specific:
            measurement.failures.append(f"o texto é largo demais para ser um nicho: {identity.reason}")
            return None
        choice = identity.category
        category = ResolveCategory(self.session).execute(choice.key, choice.name, choice.description, study.id,
                                                         choice.parent.key, choice.parent.name)
        if category.id not in {niche.id for niche in ListCategories(self.session).execute()}:
            measurement.failures.append(f"{category.name} é uma categoria, não um nicho: escolha uma subcategoria")
            return None
        return category, {term.country.upper(): term.term for term in identity.terms}

    def _choose(self, study: Study, system: str, category: Category, names: dict[str, str],
                measurement: Measurement) -> dict[str, NicheCandidateOutput]:
        searches = study.parameters["choose_searches"]
        group = f" (categoria: {category.parent.name})" if category.parent else ""
        listed = "\n".join(f"- {code}: {name}" for code, name in names.items())
        user = "\n".join([*DescribeStudyBasics().execute(searches, study.parameters["web_pages"]),
                          f"Nicho: {category.name}{group}. {category.description}".strip(),
                          f"Escolha até {study.parameters['country_count']} países desta lista (sigla: nome):", listed])
        try:
            result = CallResearch(self.session).execute(study, "study.niche.countries", system, user,
                                                        NicheCountriesOutput,
                                                        WebSearch(searches, max_pages=study.parameters["web_pages"]))
        except ClaudeCallFailed as error:
            measurement.failures.append(f"escolher os países: {error}")
            return {}
        measurement.summaries.append(result.value.summary)
        measurement.add_sources(result.sources)
        chosen = {}
        for candidate in result.value.countries:
            code = candidate.country.strip().upper()
            if code in names and code not in chosen and len(chosen) < study.parameters["country_count"]:
                chosen[code] = candidate
        if not chosen:
            measurement.failures.append("escolher os países: nenhum país da lista veio na resposta")
        return chosen

    def _country(self, study: Study, system: str, category: Category, country: str, country_name: str,
                 signals: str, labels: dict, scale: Scale, measurement: Measurement) -> StudyItem | None:
        searches = study.parameters["niche_searches"]
        group = f" (categoria: {category.parent.name})" if category.parent else ""
        networks = "\n".join(f"- {key}: {labels.get(key, key)}" for key in study.subjects)
        user = "\n".join([*DescribeStudyBasics().execute(searches, study.parameters["web_pages"]),
                          f"País do público: {country_name} ({country}).",
                          f"Nicho: {category.name}{group}. {category.description}".strip(),
                          "Redes para avaliar (identificador: nome), com o identificador exato:", networks, "",
                          signals])
        try:
            result = CallResearch(self.session).execute(
                study, f"study.niche.{country}", system, user, NicheCountryOutput,
                WebSearch(searches, country=country, max_pages=study.parameters["web_pages"]))
        except ClaudeCallFailed as error:
            measurement.failures.append(f"{country_name}: {error}")
            return None
        found = result.value
        measurement.summaries.append(f"{country_name}: {found.summary}")
        measurement.add_sources(result.sources)
        networks = {subject_key(network.key): network for network in found.networks}
        networks = {key: network for key, network in networks.items() if key in study.subjects}
        hypes = {key: network.hype for key, network in networks.items()}
        value = self._sub(scale, found.value)
        hype_score = max((clamp(hype.score) for hype in hypes.values()), default=0)
        details = {
            "category": {"key": category.slug, "name": category.name},
            "value": value, "raw_values": found.raw_values,
            "networks": {key: {**self._sub(scale, hype), "network": labels.get(key, key)}
                         for key, hype in hypes.items()},
            "network_monetization": {key: {**self._sub(scale, network.monetization), "network": labels.get(key, key)}
                                     for key, network in networks.items()},
            "country_potential": self._sub(scale, found.potential),
            "posting_from": studio_settings().creator_country,
            "posting": ReadPosting().execute(country, found.posting),
            "choice": (study.parameters.get("choice") or {}).get(country, ""),
            "topics": [topic.model_dump() for topic in found.topics],
            "verified": bool(found.sources) and (found.value.measured or any(h.measured for h in hypes.values()))}
        return StudyItem(subject=country, label=country_name, category=category.slug, category_id=category.id,
                         monetization_score=value["score"], monetization_level=value["level"],
                         hype_score=hype_score, hype_level=scale.level_for(hype_score), rationale=found.summary,
                         details=details, sources=[source.model_dump() for source in found.sources])

    def _sub(self, scale: Scale, sub: SubScoreOutput) -> dict:
        score = clamp(sub.score)
        return {"score": score, "level": scale.level_for(score), "evidence": sub.evidence, "measured": sub.measured}
