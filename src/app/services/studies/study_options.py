from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.lib.countries import ListCountries
from app.services.studies.current_study import CurrentStudy
from app.services.studies.study_prompt import LoadStudyPrompt


@dataclass
class StudyOption:
    key: str
    label: str


@dataclass
class StudyOptions:
    options: list[StudyOption]
    selected: list[str] = field(default_factory=list)


def subject_key(name: str) -> str:
    return "".join(char for char in name.lower() if char.isalnum())


class ListStudyOptions:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, view: str) -> StudyOptions:
        prompt = LoadStudyPrompt().execute(view)
        if prompt.options_source == "countries":
            countries = [StudyOption(country.code, country.name) for country in ListCountries().execute()]
            current = CurrentStudy(self.session).execute(view)
            studied = [item.subject for item in current.items] if current else []
            return StudyOptions(options=countries, selected=studied or prompt.defaults)
        if prompt.options_source == "networks":
            networks = [StudyOption(subject_key(name), name) for name in LoadStudyPrompt().execute("networks").subjects]
            return StudyOptions(options=networks, selected=[option.key for option in networks])
        options = [StudyOption(subject_key(name), name) for name in prompt.subjects]
        current = CurrentStudy(self.session).execute(view)
        known = {option.key for option in options}
        selected = [item.subject for item in current.items if item.subject in known] if current else []
        return StudyOptions(options=options, selected=selected or [option.key for option in options])
