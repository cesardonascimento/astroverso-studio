from sqlalchemy import select
from sqlalchemy.orm import Session

from app.lib.countries import ListCountries
from app.models import Study, StudyState, StudyView
from app.services.jobs import EnqueueJob
from app.services.studies.invalid_study import InvalidStudy
from app.services.studies.request_study import RUN_STEP
from app.services.studies.study_options import ListStudyOptions
from app.services.studies.study_parameters import StudyParameters

MAX_COUNTRIES = 5
MAX_NICHE_LENGTH = 120
AUTO_PARAMETERS = ("country_count", "choose_searches")


class RequestNicheStudy:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, niche: str, countries: list[str], networks: list[str], parameters: StudyParameters,
                auto: bool = False) -> Study:
        niche = " ".join(niche.split())
        if not niche:
            raise InvalidStudy("digite o nicho")
        if len(niche) > MAX_NICHE_LENGTH:
            raise InvalidStudy(f"o nicho tem no máximo {MAX_NICHE_LENGTH} letras")
        chosen = [] if auto else self._countries(countries)
        options = [option.key for option in ListStudyOptions(self.session).execute(StudyView.NICHE).options]
        subjects = [key for key in options if key in set(networks)]
        if not subjects:
            raise InvalidStudy("marque pelo menos uma rede")
        running = self.session.scalars(select(Study).where(
            Study.view == StudyView.NICHE, Study.state.in_([StudyState.QUEUED, StudyState.RUNNING]))).first()
        if running is not None:
            raise InvalidStudy("já tem um estudo de nicho em andamento")
        numbers = parameters.numbers
        if auto:
            searches = numbers["choose_searches"] + numbers["niche_searches"] * numbers["country_count"]
        else:
            numbers = {name: value for name, value in numbers.items() if name not in AUTO_PARAMETERS}
            searches = numbers["niche_searches"] * len(chosen)
        study = Study(view=StudyView.NICHE, state=StudyState.QUEUED, subjects=subjects, model=parameters.model,
                      effort=parameters.effort,
                      parameters={**numbers, "niche": niche, "countries": chosen, "auto": auto},
                      max_web_searches=searches)
        self.session.add(study)
        self.session.flush()
        EnqueueJob(self.session).execute(None, RUN_STEP, study_id=study.id)
        return study

    def _countries(self, countries: list[str]) -> list[str]:
        chosen = list(dict.fromkeys(country.upper() for country in countries if country))
        if not chosen:
            raise InvalidStudy("escolha pelo menos um país ou peça para achar os melhores")
        if len(chosen) > MAX_COUNTRIES:
            raise InvalidStudy(f"escolha no máximo {MAX_COUNTRIES} países")
        unknown = sorted(set(chosen) - {country.code for country in ListCountries().execute()})
        if unknown:
            raise InvalidStudy(f"país desconhecido: {', '.join(unknown)}")
        return chosen
