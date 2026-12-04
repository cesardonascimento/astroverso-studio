from sqlalchemy.orm import Session

from app.models import Setting
from app.services.creation_queue.read_queue_paused import PAUSED_KEY


class PauseQueue:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, paused: bool) -> None:
        self.session.merge(Setting(key=PAUSED_KEY, value="1" if paused else "0"))
        self.session.flush()
