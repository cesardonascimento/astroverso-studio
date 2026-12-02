from dataclasses import dataclass
from pathlib import PurePosixPath
from urllib.parse import unquote, urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.dependencies import page_media
from app.lib.web_media import PageMediaNotFound
from app.models import MediaItem, MediaState
from app.services.acervo.acervo_path import clean_path, file_kind, join
from app.services.acervo.import_from_provider import IMPORT_STEP
from app.services.acervo.provider_file import slug
from app.services.jobs import EnqueueJob

MAX_LINKS = 50


@dataclass(frozen=True)
class LinkImport:
    link: str
    item: MediaItem | None = None
    already: bool = False
    problem: str = ""


class ImportFromLinks:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, folder: str, text: str) -> list[LinkImport]:
        folder = clean_path(folder)
        links = list(dict.fromkeys(line.strip() for line in text.splitlines() if line.strip()))
        results = [self._import(folder, link) for link in links[:MAX_LINKS]]
        results += [LinkImport(link, problem=f"ficou de fora: no máximo {MAX_LINKS} links por vez")
                    for link in links[MAX_LINKS:]]
        return results

    def _import(self, folder: str, link: str) -> LinkImport:
        if not link.startswith("https://"):
            return LinkImport(link, problem="o link precisa começar com https://")
        try:
            media_url = page_media().execute(link)
        except PageMediaNotFound as error:
            return LinkImport(link, problem=str(error))
        name = PurePosixPath(unquote(urlparse(media_url).path)).name
        kind = file_kind(name)
        if kind == "other" or not media_url.startswith("https://"):
            return LinkImport(link, problem=f"o arquivo da página não é vídeo, imagem nem áudio ({name or media_url})")
        path = join(folder, slug(PurePosixPath(name).stem) + PurePosixPath(name).suffix.lower())
        item = self.session.scalars(select(MediaItem).where(MediaItem.path == path)).first()
        if item is not None and item.state != MediaState.FAILED:
            return LinkImport(link, item, already=True)
        if item is None:
            item = MediaItem(path=path, kind=kind, tags=[])
            self.session.add(item)
        item.state, item.last_error = MediaState.PENDING, None
        self.session.flush()
        EnqueueJob(self.session).execute(settings().instance_name, None, IMPORT_STEP, media_item_id=item.id,
                                         payload={"url": media_url})
        return LinkImport(link, item)
