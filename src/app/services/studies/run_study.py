from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.models import Study, StudyItem, StudyState, StudyView
from app.services.studies.current_study import CurrentStudy
from app.services.studies.measure_countries import MeasureCountries
from app.services.studies.measure_niche import MeasureNiche
from app.services.studies.measure_networks import MeasureNetworks
from app.services.studies.measure_topics import MeasureTopics
from app.services.studies.study_outputs import VIEW_SPECS

MEASURES = {StudyView.NETWORKS: MeasureNetworks, StudyView.COUNTRIES: MeasureCountries,
            StudyView.TOPICS: MeasureTopics, StudyView.NICHE: MeasureNiche}


class RunStudy:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, study: Study) -> str:
        previous = CurrentStudy(self.session).execute(study.view, study.country)
        measurement = MEASURES[study.view](self.session).execute(study)
        carried = (self._carried_items(previous, {item.subject for item in measurement.items})
                   if VIEW_SPECS[study.view].carries_unselected else [])
        study.prompt_text = measurement.prompt_text
        study.summary = " ".join(summary for summary in measurement.summaries if summary)
        study.sources = list(measurement.sources.values())
        study.last_error = "; ".join(measurement.failures)[:4000] or None
        study.items.clear()
        ranked = sorted(measurement.items + carried, key=lambda item: -(item.hype_score or item.monetization_score))
        for position, item in enumerate(ranked):
            item.position = position
            study.items.append(item)
        study.state = StudyState.DONE if measurement.items else StudyState.FAILED
        study.finished_at = datetime.now(UTC)
        return f"{len(measurement.items)} medidos, {len(carried)} copiados, {len(measurement.failures)} falharam"

    def _carried_items(self, previous: Study | None, measured: set[str]) -> list[StudyItem]:
        if previous is None:
            return []
        return [StudyItem(subject=item.subject, label=item.label, category=item.category,
                          monetization_level=item.monetization_level, monetization_score=item.monetization_score,
                          hype_level=item.hype_level, hype_score=item.hype_score, rationale=item.rationale,
                          category_id=item.category_id,
                          details=item.details, sources=item.sources,
                          measured_in_study_id=item.measured_in_study_id or previous.id)
                for item in previous.items if item.subject not in measured]
