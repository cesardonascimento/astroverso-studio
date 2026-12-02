from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Thumbnail


class ListThumbnails:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, limit: int = 100) -> list[Thumbnail]:
        return list(self.session.scalars(select(Thumbnail).options(selectinload(Thumbnail.versions),
                                                                   selectinload(Thumbnail.account))
                                         .order_by(Thumbnail.id.desc()).limit(limit)))
