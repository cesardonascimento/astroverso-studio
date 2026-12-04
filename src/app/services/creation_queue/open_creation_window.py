from datetime import datetime

from sqlalchemy.orm import Session

from app.services.creation_queue.release_held_jobs import ReleaseHeldJobs


def inside_window(hour: int, start: int, end: int) -> bool:
    if start == end:
        return True
    if start < end:
        return start <= hour < end
    return hour >= start or hour < end


class OpenCreationWindow:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, now: datetime, enabled: bool, start: int, end: int) -> int:
        if not enabled or not inside_window(now.hour, start, end):
            return 0
        return ReleaseHeldJobs(self.session).execute()
