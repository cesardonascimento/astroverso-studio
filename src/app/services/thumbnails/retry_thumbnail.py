from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Job, JobState, ThumbnailState
from app.services.jobs import EnqueueJob
from app.services.thumbnails.get_thumbnail import GetThumbnail


class RetryThumbnail:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, thumbnail_id: int) -> None:
        thumbnail = GetThumbnail(self.session).execute(thumbnail_id)
        if thumbnail.state != ThumbnailState.FAILED:
            raise LookupError("só dá para tentar de novo uma thumb que falhou")
        failed = self.session.scalars(select(Job).where(Job.thumbnail_id == thumbnail.id, Job.state == JobState.FAILED)
                                      .order_by(Job.id.desc())).first()
        thumbnail.state = ThumbnailState.PREPARING
        thumbnail.last_error = None
        EnqueueJob(self.session).execute(thumbnail.instance, None, failed.step if failed else thumbnail.current_step,
                                         thumbnail_id=thumbnail.id, payload=failed.payload if failed else None)
