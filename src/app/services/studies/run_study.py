from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.ai.claude import ClaudeCallFailed, WebSearch
from app.config import settings
from app.dependencies import study_generator
from app.lib.countries import ListCountries
from app.models import Study, StudyItem, StudyState
from app.services.costs import RecordLlmCall
from app.services.studies.current_study import CurrentStudy
from app.services.studies.study_options import ListStudyOptions
from app.services.studies.study_outputs import COMMON_FIELDS, VIEW_SPECS, ViewSpec
from app.services.studies.study_prompt import LoadStudyPrompt, StudyPrompt


def _clamp(score: int) -> int:
    return max(0, min(100, score))


class RunStudy:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, study: Study) -> str:
        prompt = LoadStudyPrompt().execute(study.view)
        spec = VIEW_SPECS[study.view]
        previous = CurrentStudy(self.session).execute(study.view, study.country)
        system = f"{prompt.text}\n\n## Escala\n{prompt.scale.text}"
        study.prompt_text = system
        batches = [[key] for key in study.subjects] if spec.one_call_per_subject else [list(study.subjects)]
        measured, summaries, sources, failures = [], [], {}, []
        for keys in batches:
            try:
                result = study_generator(study.model, study.effort).execute(
                    system, self._request(study, keys), spec.output, WebSearch(study.max_web_searches))
            except ClaudeCallFailed as error:
                if not spec.one_call_per_subject:
                    raise
                RecordLlmCall(self.session).execute(None, f"study.{study.view}.{keys[0]}", error.usage, study)
                failures.append(f"{keys[0]}: {error}")
                continue
            RecordLlmCall(self.session).execute(None, f"study.{study.view}", result.usage, study)
            found = getattr(result.value, "items", [result.value])
            summaries.append(getattr(result.value, "summary", ""))
            sources.update({source.url: {"url": source.url, "title": source.title} for source in result.sources})
            measured += self._measured_items(keys, prompt, found)
        carried = self._carried_items(previous, {item.subject for item in measured})
        study.summary = " ".join(summary for summary in summaries if summary)
        study.sources = list(sources.values())
        study.last_error = "; ".join(failures)[:4000] or None
        study.items.clear()
        for position, item in enumerate(sorted(measured + carried, key=lambda item: -item.monetization_score)):
            item.position = position
            study.items.append(item)
        study.state = StudyState.DONE if measured else StudyState.FAILED
        study.finished_at = datetime.now(UTC)
        return f"{len(measured)} medidos, {len(carried)} copiados, {len(failures)} falharam"

    def _measured_items(self, keys: list[str], prompt: StudyPrompt, found_items: list) -> list[StudyItem]:
        wanted = set(keys)
        items = {}
        for found in found_items:
            key = found.key.strip()
            if key not in wanted or key in items:
                continue
            score = _clamp(found.monetization_score)
            details = found.model_dump(exclude=COMMON_FIELDS)
            details["verified"] = found.verified and bool(found.sources)
            items[key] = StudyItem(
                subject=key, label=found.name, monetization_score=score,
                monetization_level=prompt.scale.level_for(score), rationale=found.rationale, details=details,
                sources=[source.model_dump() for source in found.sources])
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

    def _request(self, study: Study, keys: list[str]) -> str:
        config = settings()
        countries = {country.code: country.name for country in ListCountries().execute()}
        labels = {option.key: option.label for option in ListStudyOptions(self.session).execute(study.view).options}
        creator = countries.get(config.creator_country, config.creator_country)
        today = datetime.now(UTC).date().isoformat()
        subjects = "\n".join(f"- {key}: {labels.get(key, key)}" for key in keys)
        networks = LoadStudyPrompt().execute("networks").subjects
        lines = [f"Data de hoje: {today}.", f"O criador mora em: {creator} ({config.creator_country}).",
                 f"Redes de vídeo curto que interessam: {', '.join(networks)}.",
                 f"Você tem até {study.max_web_searches} buscas na web.",
                 "Estude só estes itens (identificador: nome) e devolva cada um com o identificador exato:", subjects]
        return "\n".join(lines)
