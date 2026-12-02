import re
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Job, JobState, MediaItem, MediaState
from app.services.acervo.acervo_path import clean_path, file_kind, join, open_storage
from app.services.acervo.import_from_provider import IMPORT_STEP
from app.services.acervo.request_description import DESCRIBABLE, WAITING


@dataclass
class AcervoItem:
    name: str
    path: str
    folder: bool
    kind: str = "folder"
    size: int = 0
    modified: datetime | None = None
    media: MediaItem | None = None


@dataclass
class AcervoFolder:
    path: str
    crumbs: list[tuple[str, str]]
    folders: list[AcervoItem] = field(default_factory=list)
    files: list[AcervoItem] = field(default_factory=list)
    downloading: list[str] = field(default_factory=list)

    @property
    def without_details(self) -> int:
        return sum(1 for item in self.files if item.kind in DESCRIBABLE
                   and (item.media is None or item.media.state == MediaState.FAILED))

    @property
    def describing(self) -> bool:
        return bool(self.downloading) or any(item.media is not None and item.media.state in WAITING
                                             for item in self.files)


class ListAcervo:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, path: str) -> AcervoFolder:
        path = clean_path(path)
        storage = open_storage()
        parts = path.split("/") if path else []
        folder = AcervoFolder(path=path, crumbs=[(part, "/".join(parts[:index + 1]))
                                                 for index, part in enumerate(parts)])
        for entry in sorted(storage.list_folder.execute(join(storage.root, path)), key=lambda e: e.name.lower()):
            item_path = join(path, entry.name)
            if entry.folder:
                folder.folders.append(AcervoItem(entry.name, item_path, True))
            else:
                folder.files.append(AcervoItem(entry.name, item_path, False, file_kind(entry.name), entry.size,
                                               entry.modified))
        details = {item.path: item for item in self.session.scalars(
            select(MediaItem).where(MediaItem.path.in_([item.path for item in folder.files])))}
        for item in folder.files:
            item.media = details.get(item.path)
        folder.downloading = self._downloading(path, {item.path for item in folder.files})
        return folder

    def _downloading(self, path: str, listed: set[str]) -> list[str]:
        children = "^" + (re.escape(path) + "/" if path else "") + "[^/]+$"
        paths = self.session.scalars(
            select(MediaItem.path).join(Job, Job.media_item_id == MediaItem.id)
            .where(Job.step == IMPORT_STEP, Job.state.in_([JobState.QUEUED, JobState.RUNNING]),
                   MediaItem.path.op("~")(children)).distinct())
        return sorted(item_path.rsplit("/", 1)[-1] for item_path in paths if item_path not in listed)
