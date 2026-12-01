from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MediaItem, MediaState
from app.services.acervo.acervo_path import InvalidAcervoItem, clean_path, file_kind

MAX_TITLE = 300


class SaveMediaDetails:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, path: str, title: str, description: str, tags: str) -> MediaItem:
        path = clean_path(path)
        if not path:
            raise InvalidAcervoItem("escolha um arquivo")
        item = self.session.scalars(select(MediaItem).where(MediaItem.path == path)).first()
        if item is None:
            item = MediaItem(path=path, kind=file_kind(path), tags=[])
            self.session.add(item)
        item.title = title.strip()[:MAX_TITLE]
        item.description = description.strip()
        item.tags = sorted({tag.strip().lower() for tag in tags.replace("\n", ",").split(",") if tag.strip()})
        if item.state != MediaState.DESCRIBING:
            item.state = MediaState.DONE
            item.last_error = None
        return item
