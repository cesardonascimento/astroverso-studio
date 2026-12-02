import httpx

from app.lib.media_providers.provider_spec import KindSpec, ProviderHit, ProviderSearchFailed, ProviderSpec
from app.lib.media_providers.read_path import read_path
from app.lib.media_providers.request_json import request_json


class SearchProvider:
    def __init__(self, client: httpx.Client | None = None):
        self.client = client

    def execute(self, spec: ProviderSpec, kind: str, query: str, page: int = 1, per_page: int = 20) -> list[ProviderHit]:
        data = request_json(self.client, spec, kind, query, page, per_page)
        kind_spec = spec.kinds[kind]
        results = read_path(data, kind_spec.results)
        if not isinstance(results, list):
            raise ProviderSearchFailed(f"não achei a lista de resultados em '{kind_spec.results}'")
        return [hit for item in results if (hit := self._hit(item, kind, kind_spec))]

    def _hit(self, item: dict, kind: str, spec: KindSpec) -> ProviderHit | None:
        identifier, download = read_path(item, spec.id), read_path(item, spec.download)
        if identifier is None or not isinstance(download, str) or not download:
            return None
        return ProviderHit(
            id=str(identifier), kind=kind, download=download,
            preview=self._text(item, spec.preview), clip=self._text(item, spec.clip),
            title=self._text(item, spec.title), author=self._text(item, spec.author),
            width=self._number(item, spec.width, int), height=self._number(item, spec.height, int),
            duration=self._number(item, spec.duration, float), page=self._text(item, spec.page))

    def _text(self, item: dict, path: str) -> str:
        value = read_path(item, path) if path else None
        return str(value) if value is not None else ""

    def _number(self, item: dict, path: str, kind: type):
        value = read_path(item, path) if path else None
        try:
            return kind(value) if value is not None else None
        except (TypeError, ValueError):
            return None
