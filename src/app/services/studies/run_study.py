from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.ai.claude import WebSearch
from app.config import settings
from app.dependencies import study_generator
from app.lib.countries import ListCountries
from app.models import Study, StudyItem, StudyState
from app.services.costs import RecordLlmCall
from app.services.studies.networks_output import NetworksOutput
from app.services.studies.study_prompt import LoadStudyPrompt, StudyPrompt


def _slug(name: str) -> str:
    return "".join(char for char in name.lower() if char.isalnum())


def _clamp(score: int) -> int:
    return max(0, min(100, score))


class RunStudy:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, study: Study) -> str:
        prompt = LoadStudyPrompt().execute(study.view)
        config = settings()
        system = f"{prompt.text}\n\n## Escala\n{prompt.scale.text}"
        study.model = config.study_model
        study.prompt_text = system
        result = study_generator().execute(system, self._request(prompt), NetworksOutput,
                                           WebSearch(config.study_web_searches))
        RecordLlmCall(self.session).execute(None, f"study.{study.view}", result.usage, study)
        study.summary = result.value.summary
        study.sources = [{"url": source.url, "title": source.title} for source in result.sources]
        study.items.clear()
        for position, network in enumerate(result.value.networks):
            study.items.append(StudyItem(
                position=position, subject=_slug(network.name), label=network.name,
                monetization_score=_clamp(network.monetization_score),
                monetization_level=prompt.scale.level_for(_clamp(network.monetization_score)),
                rationale=network.rationale,
                details={"trend": network.trend, "programs": [program.model_dump() for program in network.programs]},
                sources=[source.model_dump() for source in network.sources]))
        study.state = StudyState.DONE
        study.finished_at = datetime.now(UTC)
        return f"{len(study.items)} itens, {result.usage.web_searches} buscas"

    def _request(self, prompt: StudyPrompt) -> str:
        config = settings()
        countries = {country.code: country.name for country in ListCountries().execute()}
        creator = countries.get(config.creator_country, config.creator_country)
        today = datetime.now(UTC).date().isoformat()
        return (f"Data de hoje: {today}.\nO criador mora em: {creator} ({config.creator_country}).\n"
                f"Redes para estudar, nesta ordem: {', '.join(prompt.subjects)}.")
