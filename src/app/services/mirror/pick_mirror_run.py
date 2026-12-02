from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import MirrorRun, MirrorState
from app.services.settings import studio_settings

DUE_AFTER = timedelta(hours=24)
RETRY_AFTER = timedelta(hours=1)


class PickMirrorRun:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, now: datetime) -> int | None:
        run = self.session.scalars(select(MirrorRun).where(MirrorRun.state == MirrorState.QUEUED)
                                   .order_by(MirrorRun.id).limit(1)).first()
        if run is None:
            if not studio_settings().webdav_url or not self._due(now):
                return None
            run = MirrorRun(manual=False, uploaded=0, deleted=0, failed=0)
            self.session.add(run)
        run.state = MirrorState.RUNNING
        run.started_at = now
        self.session.flush()
        return run.id

    def _due(self, now: datetime) -> bool:
        last_done = self.session.scalar(select(func.max(MirrorRun.finished_at))
                                        .where(MirrorRun.state == MirrorState.DONE))
        if last_done is not None and now - last_done < DUE_AFTER:
            return False
        last_try = self.session.scalar(select(func.max(MirrorRun.started_at)))
        return last_try is None or now - last_try >= RETRY_AFTER
