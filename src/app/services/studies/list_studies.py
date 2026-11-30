from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Study


class ListStudies:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, view: str, country: str | None = None, limit: int = 50) -> list[Study]:
        query = select(Study).where(Study.view == view).order_by(Study.id.desc()).limit(limit)
        if country is not None:
            query = query.where(Study.country == country)
        return list(self.session.scalars(query))
