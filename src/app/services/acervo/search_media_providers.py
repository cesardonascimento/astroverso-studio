from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import search_provider
from app.lib.media_providers import ProviderHit, ProviderSearchFailed
from app.models import MediaProvider
from app.services.acervo.provider_file import imported_items, provider_file_stem
from app.services.media_providers import spec_of


@dataclass
class ProviderResults:
    provider: MediaProvider
    hits: list[ProviderHit] = field(default_factory=list)
    problem: str | None = None
    imported: dict[str, str] = field(default_factory=dict)


class SearchMediaProviders:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, text: str, kind: str = "", orientation: str = "", duration: str = "",
                per_page: int = 12) -> list[ProviderResults]:
        kind = kind or "video"
        providers = self.session.scalars(select(MediaProvider).where(MediaProvider.active)
                                         .order_by(MediaProvider.name)).all()
        answers = []
        for provider in providers:
            if kind not in provider.kinds or not text.strip():
                continue
            answer = ProviderResults(provider)
            try:
                hits = search_provider().execute(spec_of(provider), kind, text.strip(), per_page=per_page)
            except ProviderSearchFailed as error:
                answer.problem = str(error)
            else:
                answer.hits = [hit for hit in hits if self._fits(hit, orientation, duration)]
                answer.imported = self._imported(provider, answer.hits)
            answers.append(answer)
        return answers

    def _fits(self, hit: ProviderHit, orientation: str, duration: str) -> bool:
        if orientation and hit.width and hit.height:
            vertical, horizontal = hit.height > hit.width * 1.05, hit.width > hit.height * 1.05
            shape = "vertical" if vertical else "horizontal" if horizontal else "square"
            if shape != orientation:
                return False
        if duration and hit.duration is not None:
            size = "short" if hit.duration <= 10 else "medium" if hit.duration <= 60 else "long"
            if size != duration:
                return False
        return True

    def _imported(self, provider: MediaProvider, hits: list[ProviderHit]) -> dict[str, str]:
        stems = {provider_file_stem(provider.name, hit.id): hit.id for hit in hits}
        return {stems[stem]: item.path for stem, item in imported_items(self.session, list(stems)).items()}
