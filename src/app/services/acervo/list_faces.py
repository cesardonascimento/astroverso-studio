from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MediaItem, MediaState
from app.services.acervo.fetch_media_file import fetch_media_file

MAX_FACES = 6


@dataclass(frozen=True)
class Face:
    path: str
    file: Path
    description: str


class ListFaces:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, folder: str, workspace: Path) -> list[Face]:
        if not folder.strip():
            return []
        prefix = folder.strip().rstrip("/") + "/"
        items = self.session.scalars(select(MediaItem).where(MediaItem.kind == "image", MediaItem.state == MediaState.DONE,
                                                            MediaItem.path.startswith(prefix, autoescape=True),
                                                            MediaItem.path.not_like("%-recorte-%"))
                                     .order_by(MediaItem.path).limit(MAX_FACES))
        faces = []
        for number, item in enumerate(items):
            file = fetch_media_file(item, workspace / f"rosto-{number}")
            faces.append(Face(item.path, file, (item.title or item.description or "")[:200]))
        return faces
