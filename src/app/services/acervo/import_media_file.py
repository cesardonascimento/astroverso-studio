import mimetypes
import shutil
from pathlib import Path, PurePosixPath

from sqlalchemy.orm import Session

from app.config import settings
from app.dependencies import download_media
from app.models import MediaItem, MediaState
from app.services.acervo.acervo_path import join, open_storage
from app.services.acervo.request_description import DESCRIBE_STEP
from app.services.jobs import EnqueueJob


class ImportMediaFile:
    def __init__(self, session: Session, workspace: Path):
        self.session = session
        self.workspace = workspace

    def execute(self, item: MediaItem, url: str) -> None:
        folder = self.workspace / "acervo" / f"importar-{item.id}"
        try:
            local = download_media().execute(url, folder / f"arquivo{PurePosixPath(item.path).suffix}")
            storage = open_storage()
            content_type = mimetypes.guess_type(item.path)[0] or "application/octet-stream"
            storage.upload_file.execute(local, join(storage.root, item.path), content_type)
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        item.state = MediaState.PENDING
        EnqueueJob(self.session).execute(settings().instance_name, None, DESCRIBE_STEP, media_item_id=item.id)
