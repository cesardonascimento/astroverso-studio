from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import MirrorRun, MirrorState


class ResumeInterruptedMirror:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> None:
        self.session.execute(update(MirrorRun).where(MirrorRun.state == MirrorState.RUNNING)
                             .values(state=MirrorState.QUEUED))
