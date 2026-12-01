from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MediaProvider


class ListMediaProviders:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, only_active: bool = False) -> list[MediaProvider]:
        query = select(MediaProvider).order_by(MediaProvider.name)
        if only_active:
            query = query.where(MediaProvider.active)
        return list(self.session.scalars(query))
