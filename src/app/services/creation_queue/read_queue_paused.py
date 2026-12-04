from sqlalchemy.orm import Session

from app.models import Setting

PAUSED_KEY = "creation_queue_paused"


class ReadQueuePaused:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> bool:
        row = self.session.get(Setting, PAUSED_KEY)
        return row is not None and row.value == "1"
