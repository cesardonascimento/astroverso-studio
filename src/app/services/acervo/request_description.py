from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import MediaItem, MediaState
from app.services.acervo.acervo_path import clean_path, file_kind
from app.services.jobs import EnqueueJob

DESCRIBE_STEP = "acervo.describe"
DESCRIBABLE = ("video", "image", "audio")
WAITING = (MediaState.PENDING, MediaState.DESCRIBING)


class RequestDescription:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, paths: list[str]) -> int:
        requested = 0
        for path in (clean_path(path) for path in paths):
            if file_kind(path) not in DESCRIBABLE:
                continue
            item = self.session.scalars(select(MediaItem).where(MediaItem.path == path)).first()
            if item is None:
                item = MediaItem(path=path, kind=file_kind(path), tags=[])
                self.session.add(item)
            elif item.state in WAITING:
                continue
            item.state = MediaState.PENDING
            item.last_error = None
            self.session.flush()
            EnqueueJob(self.session).execute(settings().instance_name, None, DESCRIBE_STEP, media_item_id=item.id)
            requested += 1
        return requested
