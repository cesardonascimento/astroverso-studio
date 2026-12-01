from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import MediaItem, MediaProvider, MediaState
from app.services.acervo.acervo_path import InvalidAcervoItem, clean_name, join
from app.services.acervo.provider_file import (imported_items, provider_file_stem, provider_file_suffix,
                                               search_folder)
from app.services.jobs import EnqueueJob

IMPORT_STEP = "acervo.import"


class ImportFromProvider:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, provider_id: int, kind: str, hit_id: str, download_url: str, query: str) -> MediaItem:
        provider = self.session.get(MediaProvider, provider_id)
        if provider is None or kind not in provider.kinds:
            raise InvalidAcervoItem("banco de mídia não encontrado")
        if not download_url.startswith("https://"):
            raise InvalidAcervoItem("link de download inválido")
        stem = provider_file_stem(provider.name, hit_id)
        existing = imported_items(self.session, [stem]).get(stem)
        if existing is not None:
            return existing
        path = join(clean_name(provider.name), clean_name(search_folder(query)),
                    stem + provider_file_suffix(download_url, kind))
        item = self.session.scalars(select(MediaItem).where(MediaItem.path == path)).first()
        if item is None:
            item = MediaItem(path=path, kind=kind, tags=[])
            self.session.add(item)
        item.state, item.last_error = MediaState.PENDING, None
        self.session.flush()
        EnqueueJob(self.session).execute(settings().instance_name, None, IMPORT_STEP, media_item_id=item.id,
                                         payload={"url": download_url})
        return item
