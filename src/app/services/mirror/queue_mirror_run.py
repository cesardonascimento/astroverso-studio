from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MirrorRun, MirrorState
from app.services.settings import studio_settings


class MirrorNotConfigured(ValueError):
    pass


class QueueMirrorRun:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> MirrorRun:
        if not studio_settings().webdav_url:
            raise MirrorNotConfigured("Preencha e salve o endereço do WebDAV antes.")
        pending = self.session.scalars(select(MirrorRun).where(
            MirrorRun.state.in_([MirrorState.QUEUED, MirrorState.RUNNING]))).first()
        if pending is not None:
            return pending
        run = MirrorRun(state=MirrorState.QUEUED, manual=True, uploaded=0, deleted=0, failed=0)
        self.session.add(run)
        self.session.flush()
        return run
