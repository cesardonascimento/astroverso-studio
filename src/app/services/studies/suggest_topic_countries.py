from sqlalchemy.orm import Session

from app.models import StudyView
from app.services.studies.current_study import CurrentStudy
from app.services.studies.list_study_countries import ListStudyCountries


class SuggestTopicCountries:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> list[str]:
        countries = CurrentStudy(self.session).execute(StudyView.COUNTRIES)
        if countries is None:
            return []
        studied = set(ListStudyCountries(self.session).execute(StudyView.TOPICS))
        ranked = sorted(countries.items, key=lambda item: -item.monetization_score)
        return [item.subject for item in ranked if item.subject not in studied]
