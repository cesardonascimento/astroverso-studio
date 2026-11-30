from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Study, StudyState


class CurrentStudy:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, view: str, country: str | None = None) -> Study | None:
        query = (select(Study).where(Study.view == view, Study.state == StudyState.DONE)
                 .options(selectinload(Study.items)).order_by(Study.finished_at.desc(), Study.id.desc()).limit(1))
        if country is not None:
            query = query.where(Study.country == country)
        return self.session.scalars(query).first()
