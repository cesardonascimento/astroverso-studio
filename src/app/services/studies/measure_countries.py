from sqlalchemy.orm import Session

from app.ai.claude import ClaudeCallFailed, WebSearch
from app.services.settings import studio_settings
from app.models import Study, StudyItem
from app.services.studies.call_research import CallResearch
from app.services.studies.measurement import Measurement, clamp
from app.services.studies.study_context import DescribeStudyContext
from app.services.studies.study_options import ListStudyOptions, subject_key
from app.services.studies.study_outputs import CountryProfileOutput, CountryValueOutput, ValueComparisonOutput
from app.services.studies.study_prompt import LoadStudyPrompt, StudyPrompt

VERDICTS = {"sim": "sim", "parcial": "parcial", "não": "não", "nao": "não"}
SUBSCORES = {"value": "Valor do público", "audience": "Tamanho do público", "growth": "Crescimento",
             "access": "Acessibilidade"}


class MeasureCountries:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, study: Study) -> Measurement:
        profile_prompt = LoadStudyPrompt().execute(study.view)
        value_prompt = LoadStudyPrompt().execute("countries_value")
        scale = f"\n\n## Escala\n{profile_prompt.scale.text}"
        value_system, profile_system = value_prompt.text + scale, profile_prompt.text + scale
        measurement = Measurement(prompt_text=f"# Comparação de valor\n\n{value_system}\n\n"
                                              f"# Perfil de cada país\n\n{profile_system}")
        labels = {option.key: option.label for option in ListStudyOptions(self.session).execute(study.view).options}
        values = self._values(study, value_system, labels, measurement)
        for key in study.subjects:
            try:
                profile = self._profile(study, profile_system, labels, key, measurement)
            except ClaudeCallFailed as error:
                measurement.failures.append(f"{key}: {error}")
                continue
            measurement.items.append(self._item(profile_prompt, key, profile, values.get(key)))
        return measurement

    def _values(self, study: Study, system: str, labels: dict, measurement: Measurement) -> dict:
        user = DescribeStudyContext().execute(labels, list(study.subjects), study.parameters["comparison_searches"],
                                              study.parameters["web_pages"])
        web = WebSearch(study.parameters["comparison_searches"], max_pages=study.parameters["web_pages"])
        try:
            result = CallResearch(self.session).execute(study, "study.countries.value", system, user,
                                                        ValueComparisonOutput, web)
        except ClaudeCallFailed as error:
            measurement.failures.append(f"comparação de valor: {error}")
            return {}
        measurement.summaries.append(result.value.summary)
        measurement.add_sources(result.sources)
        return {item.key.strip(): item for item in result.value.items}

    def _profile(self, study: Study, system: str, labels: dict, key: str,
                 measurement: Measurement) -> CountryProfileOutput:
        user = DescribeStudyContext().execute(labels, [key], study.parameters["country_searches"],
                                              study.parameters["web_pages"])
        web = WebSearch(study.parameters["country_searches"], max_pages=study.parameters["web_pages"])
        result = CallResearch(self.session).execute(study, f"study.countries.{key}", system, user,
                                                    CountryProfileOutput, web)
        measurement.add_sources(result.sources)
        return result.value

    def _item(self, prompt: StudyPrompt, key: str, profile: CountryProfileOutput,
              value: CountryValueOutput | None) -> StudyItem:
        subscores = {"audience": profile.audience, "growth": profile.growth, "access": profile.access}
        if value is not None:
            subscores["value"] = value.value
        weights = {name: int(weight) for name, weight in (prompt.weights or {}).items() if name in subscores}
        total = sum(weights.values()) or 1
        score = clamp(round(sum(clamp(subscores[name].score) * weight for name, weight in weights.items()) / total))
        measured = [name for name in ("value", "audience", "growth") if name in subscores and subscores[name].measured]
        sources = profile.sources + (value.sources if value else [])
        details = {
            "subscores": {name: {"label": SUBSCORES[name], "score": clamp(subscores[name].score),
                                 "level": prompt.scale.level_for(clamp(subscores[name].score)),
                                 "evidence": subscores[name].evidence, "measured": subscores[name].measured,
                                 "weight": weights.get(name, 0)}
                          for name in SUBSCORES if name in subscores},
            "raw_values": value.raw_values if value else [], "language": profile.language,
            "networks": [network.model_dump() for network in profile.networks], "trend": profile.trend,
            "posting_from": studio_settings().creator_country, "posting": self._posting(key, profile),
            "verified": len(measured) >= 2 and bool(sources)}
        return StudyItem(subject=key, label=profile.name, monetization_score=score,
                         monetization_level=prompt.scale.level_for(score), rationale=profile.rationale,
                         details=details, sources=[source.model_dump() for source in sources])

    def _posting(self, key: str, profile: CountryProfileOutput) -> dict:
        networks = LoadStudyPrompt().execute("networks").subjects
        if key == studio_settings().creator_country:
            return {subject_key(name): {"reach": "sim", "monetization": "sim", "how": "É o país do criador.",
                                        "source_url": "", "official": False, "measured": True}
                    for name in networks}
        known = {subject_key(name) for name in networks}
        posting = {}
        for item in profile.posting:
            network = subject_key(item.network)
            if network not in known or network in posting:
                continue
            measured = item.source_url.startswith(("https://", "http://"))
            posting[network] = {"reach": VERDICTS.get(item.reach.strip().lower(), "não"),
                                "monetization": VERDICTS.get(item.monetization.strip().lower(), "não"),
                                "how": item.how, "source_url": item.source_url if measured else "",
                                "official": item.official and measured, "measured": measured}
        return posting
