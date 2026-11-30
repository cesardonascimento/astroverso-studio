from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.ai.claude import WebSearch
from app.config import settings
from app.dependencies import study_generator
from app.lib.countries import ListCountries
from app.models import Study, StudyItem, StudyState
from app.services.costs import RecordLlmCall
from app.services.studies.current_study import CurrentStudy
from app.services.studies.networks_output import NetworksOutput
from app.services.studies.study_options import ListStudyOptions
from app.services.studies.study_prompt import LoadStudyPrompt, StudyPrompt


def _clamp(score: int) -> int:
    return max(0, min(100, score))


class RunStudy:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, study: Study) -> str:
        prompt = LoadStudyPrompt().execute(study.view)
        previous = CurrentStudy(self.session).execute(study.view, study.country)
        system = f"{prompt.text}\n\n## Escala\n{prompt.scale.text}"
        study.prompt_text = system
        result = study_generator(study.model, study.effort).execute(
            system, self._request(study), NetworksOutput, WebSearch(study.max_web_searches))
        RecordLlmCall(self.session).execute(None, f"study.{study.view}", result.usage, study)
        study.summary = result.value.summary
        study.sources = [{"url": source.url, "title": source.title} for source in result.sources]
        measured = self._measured_items(study, prompt, result.value)
        carried = self._carried_items(previous, {item.subject for item in measured})
        study.items.clear()
        for position, item in enumerate(sorted(measured + carried, key=lambda item: -item.monetization_score)):
            item.position = position
            study.items.append(item)
        study.state = StudyState.DONE
        study.finished_at = datetime.now(UTC)
        return f"{len(measured)} medidos, {len(carried)} copiados, {result.usage.web_searches} buscas"

    def _measured_items(self, study: Study, prompt: StudyPrompt, output: NetworksOutput) -> list[StudyItem]:
        wanted = set(study.subjects)
        items = {}
        for network in output.networks:
            if network.key not in wanted or network.key in items:
                continue
            score = _clamp(network.monetization_score)
            items[network.key] = StudyItem(
                subject=network.key, label=network.name, monetization_score=score,
                monetization_level=prompt.scale.level_for(score), rationale=network.rationale,
                details={"trend": network.trend, "verified": network.verified and bool(network.sources),
                         "programs": [program.model_dump() for program in network.programs]},
                sources=[source.model_dump() for source in network.sources])
        return list(items.values())

    def _carried_items(self, previous: Study | None, measured: set[str]) -> list[StudyItem]:
        if previous is None:
            return []
        return [StudyItem(subject=item.subject, label=item.label, category=item.category,
                          monetization_level=item.monetization_level, monetization_score=item.monetization_score,
                          hype_level=item.hype_level, hype_score=item.hype_score, rationale=item.rationale,
                          details=item.details, sources=item.sources,
                          measured_in_study_id=item.measured_in_study_id or previous.id)
                for item in previous.items if item.subject not in measured]

    def _request(self, study: Study) -> str:
        config = settings()
        countries = {country.code: country.name for country in ListCountries().execute()}
        labels = {option.key: option.label for option in ListStudyOptions(self.session).execute(study.view).options}
        creator = countries.get(config.creator_country, config.creator_country)
        today = datetime.now(UTC).date().isoformat()
        subjects = "\n".join(f"- {key}: {labels.get(key, key)}" for key in study.subjects)
        return (f"Data de hoje: {today}.\nO criador mora em: {creator} ({config.creator_country}).\n"
                f"Você tem até {study.max_web_searches} buscas na web para {len(study.subjects)} redes.\n"
                f"Estude só estas redes (identificador: nome) e devolva cada uma com o identificador exato:\n"
                f"{subjects}")
