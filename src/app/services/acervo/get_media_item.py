from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MediaItem
from app.services.acervo.acervo_path import clean_path


class GetMediaItem:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, path: str) -> MediaItem | None:
        return self.session.scalars(select(MediaItem).where(MediaItem.path == clean_path(path))).first()
