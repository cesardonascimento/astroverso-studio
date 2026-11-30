from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Study


class GetStudy:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, study_id: int) -> Study:
        study = self.session.scalars(
            select(Study).where(Study.id == study_id).options(selectinload(Study.items))).first()
        if study is None:
            raise LookupError(f"estudo {study_id} não encontrado")
        return study
