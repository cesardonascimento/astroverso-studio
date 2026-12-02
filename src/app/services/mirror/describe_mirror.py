from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import MirrorFile, MirrorRun, MirrorState
from app.services.settings import studio_settings


@dataclass
class MirrorStatus:
    configured: bool
    folder: str
    files: int
    last_run: MirrorRun | None
    last_done: MirrorRun | None
    busy: bool


class DescribeMirror:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> MirrorStatus:
        config = studio_settings()
        last_run = self.session.scalars(select(MirrorRun).order_by(MirrorRun.id.desc()).limit(1)).first()
        last_done = self.session.scalars(select(MirrorRun).where(MirrorRun.state == MirrorState.DONE)
                                         .order_by(MirrorRun.id.desc()).limit(1)).first()
        files = self.session.scalar(select(func.count()).select_from(MirrorFile)) or 0
        busy = last_run is not None and last_run.state in (MirrorState.QUEUED, MirrorState.RUNNING)
        return MirrorStatus(bool(config.webdav_url), config.webdav_mirror_dir, files, last_run, last_done, busy)
