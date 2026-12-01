import shutil
from pathlib import Path

from sqlalchemy.orm import Session

from app.models import MediaItem, MediaState
from app.services.acervo.fetch_media_file import fetch_media_file
from app.services.acervo.find_moments import FindMoments


class MarkMoments:
    def __init__(self, session: Session, workspace: Path):
        self.session = session
        self.workspace = workspace

    def execute(self, item: MediaItem) -> str:
        folder = self.workspace / "acervo" / str(item.id)
        shutil.rmtree(folder, ignore_errors=True)
        try:
            item.moments = FindMoments(self.session).execute(item, fetch_media_file(item, folder), folder)
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        item.state = MediaState.DONE
        item.last_error = None
        return f"{len(item.moments)} momentos"
