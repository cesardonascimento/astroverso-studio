from sqlalchemy import select
from sqlalchemy.orm import Session

from app.lib.countries import ListCountries
from app.models import Study, StudyState
from app.services.jobs import EnqueueJob
from app.services.studies.invalid_study import InvalidStudy
from app.services.studies.study_options import ListStudyOptions
from app.services.studies.study_outputs import VIEW_SPECS
from app.services.studies.study_parameters import StudyParameters
from app.services.studies.study_prompt import LoadStudyPrompt

RUN_STEP = "study"


class RequestStudy:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, instance: str, view: str, subjects: list[str], parameters: StudyParameters,
                country: str | None = None) -> Study:
        prompt = LoadStudyPrompt().execute(view)
        if VIEW_SPECS[view].needs_country:
            if country not in {item.code for item in ListCountries().execute()}:
                raise InvalidStudy("escolha o país do estudo")
        else:
            country = None
        known = [option.key for option in ListStudyOptions(self.session).execute(view).options]
        chosen = [key for key in known if key in set(subjects)]
        if not chosen:
            raise InvalidStudy("marque pelo menos um item para estudar")
        unknown = sorted(set(subjects) - set(known))
        if unknown:
            raise InvalidStudy(f"item desconhecido: {', '.join(unknown)}")
        running = self.session.scalars(select(Study).where(
            Study.view == view, Study.country.is_(None) if country is None else Study.country == country,
            Study.state.in_([StudyState.QUEUED, StudyState.RUNNING]))).first()
        if running is not None:
            raise InvalidStudy(f"já tem um estudo de {prompt.name} em andamento")
        numbers = parameters.numbers
        study = Study(view=view, country=country, instance=instance, state=StudyState.QUEUED, subjects=chosen,
                      model=parameters.model, effort=parameters.effort, parameters=numbers,
                      max_web_searches=numbers.get("web_searches") or numbers.get("country_searches", 0))
        self.session.add(study)
        self.session.flush()
        EnqueueJob(self.session).execute(instance, None, RUN_STEP, study_id=study.id)
        return study
