from sqlalchemy.orm import Session

from app.models import Thumbnail, ThumbnailState
from app.services.jobs import EnqueueJob


class QueueRevision:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, thumbnail: Thumbnail, step: str, payload: dict) -> None:
        thumbnail.state = ThumbnailState.PREPARING
        thumbnail.current_step = step
        thumbnail.last_error = None
        EnqueueJob(self.session).execute(thumbnail.instance, None, step, thumbnail_id=thumbnail.id, payload=payload)
