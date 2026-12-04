from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import download_media
from app.lib.media_providers import MediaDownloadFailed, ProviderHit
from app.models import MediaItem, MediaProvider
from app.services.acervo.fetch_media_file import fetch_media_file
from app.services.acervo.import_from_provider import ImportFromProvider
from app.services.acervo.provider_file import provider_file_stem
from app.services.acervo.search_acervo import AcervoQuery, SearchAcervo
from app.services.acervo.search_media_providers import SearchMediaProviders

BANK_HITS = 6
CHECKED_ACERVO_HITS = 3
CHECKED_BANK_HITS = 8


@dataclass
class ResolvedMaterial:
    image: Image.Image
    path: str
    origin: str


@dataclass
class MaterialCandidate:
    preview: Path
    origin: str
    description: str
    item: MediaItem | None = None
    provider: MediaProvider | None = None
    hit: ProviderHit | None = None


class ResolveMaterial:
    def __init__(self, session: Session, workspace: Path):
        self.session = session
        self.workspace = workspace

    def execute(self, query: str, folder: Path, bank_query: str = "",
                choose: Callable[[list[MaterialCandidate]], int | None] | None = None) -> ResolvedMaterial | None:
        if not query.strip():
            return None
        if choose is not None:
            return self._checked(query, bank_query.strip() or query, folder, choose)
        hits = SearchAcervo(self.session).execute(AcervoQuery(text=query, kind="image"), limit=1)
        if hits:
            return self._open(hits[0].item, folder, "acervo")
        found = self._from_banks(query, bank_query.strip() or query)
        return self._open(found[0], folder, found[1]) if found else None

    def _checked(self, query: str, bank_query: str, folder: Path,
                 choose: Callable[[list[MaterialCandidate]], int | None]) -> ResolvedMaterial | None:
        candidates = self._acervo_candidates(query, folder) + self._bank_candidates(bank_query, folder)
        if not candidates:
            return None
        chosen = choose(candidates)
        if chosen is None or not 0 <= chosen < len(candidates):
            return None
        candidate = candidates[chosen]
        item = candidate.item or ImportFromProvider(self.session).execute(
            candidate.provider.id, "image", candidate.hit.id, candidate.hit.download, query, self.workspace)
        return self._open(item, folder, candidate.origin)

    def _acervo_candidates(self, query: str, folder: Path) -> list[MaterialCandidate]:
        hits = SearchAcervo(self.session).execute(AcervoQuery(text=query, kind="image"), limit=CHECKED_ACERVO_HITS)
        return [MaterialCandidate(fetch_media_file(hit.item, folder / f"acervo-{number}"), "acervo",
                                  hit.item.title or hit.item.path, item=hit.item)
                for number, hit in enumerate(hits)]

    def _bank_candidates(self, query: str, folder: Path) -> list[MaterialCandidate]:
        candidates = []
        for answer in SearchMediaProviders(self.session).execute(query, "image", per_page=CHECKED_BANK_HITS):
            for hit in sorted(answer.hits, key=self._wide_first):
                imported = answer.imported.get(provider_file_stem(answer.provider.name, hit.id))
                item = (self.session.scalars(select(MediaItem).where(MediaItem.path == imported)).first()
                        if imported else None)
                link = hit.preview or hit.download
                if not link.startswith("https://"):
                    continue
                try:
                    preview = download_media().execute(link, folder / "previas" / f"{len(candidates)}.img")
                except (MediaDownloadFailed, ValueError):
                    continue
                candidates.append(MaterialCandidate(preview, answer.provider.name, hit.title or query, item=item,
                                                    provider=answer.provider, hit=hit))
        return candidates

    def _from_banks(self, query: str, bank_query: str) -> tuple[MediaItem, str] | None:
        for answer in SearchMediaProviders(self.session).execute(bank_query, "image", per_page=BANK_HITS):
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
