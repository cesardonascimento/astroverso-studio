from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Study, StudyState
from app.services.jobs import EnqueueJob
from app.services.studies.invalid_study import InvalidStudy
from app.services.studies.study_prompt import LoadStudyPrompt

RUN_STEP = "study"


class RequestStudy:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, instance: str, view: str, country: str | None = None) -> Study:
        prompt = LoadStudyPrompt().execute(view)
        running = self.session.scalars(select(Study).where(
            Study.view == view, Study.country.is_(None) if country is None else Study.country == country,
            Study.state.in_([StudyState.QUEUED, StudyState.RUNNING]))).first()
        if running is not None:
            raise InvalidStudy(f"já tem um estudo de {prompt.name} em andamento")
        study = Study(view=view, country=country, instance=instance, state=StudyState.QUEUED)
        self.session.add(study)
        self.session.flush()
        EnqueueJob(self.session).execute(instance, None, RUN_STEP, study_id=study.id)
        return study
