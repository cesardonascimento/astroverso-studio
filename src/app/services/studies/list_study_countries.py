from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Study


class ListStudyCountries:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, view: str) -> list[str]:
        query = (select(Study.country).where(Study.view == view, Study.country.is_not(None))
                 .group_by(Study.country).order_by(func.max(Study.id).desc()))
        return list(self.session.scalars(query))
