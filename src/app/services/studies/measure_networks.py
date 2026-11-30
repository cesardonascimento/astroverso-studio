from sqlalchemy.orm import Session

from app.ai.claude import WebSearch
from app.models import Study, StudyItem
from app.services.studies.call_research import CallResearch
from app.services.studies.measurement import Measurement, clamp
from app.services.studies.study_context import DescribeStudyContext
from app.services.studies.study_options import ListStudyOptions
from app.services.studies.study_outputs import NetworksOutput
from app.services.studies.study_prompt import LoadStudyPrompt


class MeasureNetworks:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, study: Study) -> Measurement:
        prompt = LoadStudyPrompt().execute(study.view)
        system = f"{prompt.text}\n\n## Escala\n{prompt.scale.text}"
        labels = {option.key: option.label for option in ListStudyOptions(self.session).execute(study.view).options}
        searches = study.parameters.get("web_searches", study.max_web_searches)
        user = DescribeStudyContext().execute(labels, list(study.subjects), searches)
        result = CallResearch(self.session).execute(study, "study.networks", system, user, NetworksOutput,
                                                    WebSearch(searches))
        measurement = Measurement(prompt_text=system, summaries=[result.value.summary])
        measurement.add_sources(result.sources)
        found = {}
        for network in result.value.items:
            key = network.key.strip()
            if key not in study.subjects or key in found:
                continue
            score = clamp(network.monetization_score)
            found[key] = StudyItem(
                subject=key, label=network.name, monetization_score=score,
                monetization_level=prompt.scale.level_for(score), rationale=network.rationale,
                details={"trend": network.trend, "verified": network.verified and bool(network.sources),
                         "programs": [program.model_dump() for program in network.programs]},
                sources=[source.model_dump() for source in network.sources])
        measurement.items = list(found.values())
        return measurement
