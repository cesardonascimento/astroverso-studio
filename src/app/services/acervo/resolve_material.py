from dataclasses import dataclass
from pathlib import Path

from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.lib.media_providers import ProviderHit
from app.models import MediaItem
from app.services.acervo.fetch_media_file import fetch_media_file
from app.services.acervo.import_from_provider import ImportFromProvider
from app.services.acervo.provider_file import provider_file_stem
from app.services.acervo.search_acervo import AcervoQuery, SearchAcervo
from app.services.acervo.search_media_providers import SearchMediaProviders

BANK_HITS = 6


@dataclass
class ResolvedMaterial:
    image: Image.Image
    path: str
    origin: str


class ResolveMaterial:
    def __init__(self, session: Session, workspace: Path):
        self.session = session
        self.workspace = workspace

    def execute(self, query: str, folder: Path) -> ResolvedMaterial | None:
        if not query.strip():
            return None
        hits = SearchAcervo(self.session).execute(AcervoQuery(text=query, kind="image"), limit=1)
        if hits:
            return self._open(hits[0].item, folder, "acervo")
        found = self._from_banks(query)
        return self._open(found[0], folder, found[1]) if found else None

    def _from_banks(self, query: str) -> tuple[MediaItem, str] | None:
        for answer in SearchMediaProviders(self.session).execute(query, "image", per_page=BANK_HITS):
            if not answer.hits:
                continue
            hit = sorted(answer.hits, key=self._wide_first)[0]
            imported = answer.imported.get(provider_file_stem(answer.provider.name, hit.id))
            item = (self.session.scalars(select(MediaItem).where(MediaItem.path == imported)).first() if imported
                    else ImportFromProvider(self.session).execute(answer.provider.id, "image", hit.id, hit.download,
                                                                  query, self.workspace))
            return item, answer.provider.name
        return None

    def _wide_first(self, hit: ProviderHit) -> int:
        return 0 if hit.width and hit.height and hit.width > hit.height * 1.05 else 1

    def _open(self, item: MediaItem, folder: Path, origin: str) -> ResolvedMaterial:
        image = Image.open(fetch_media_file(item, folder))
        image.load()
        return ResolvedMaterial(image, item.path, origin)
