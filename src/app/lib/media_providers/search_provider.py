from urllib.parse import quote, urlencode

import httpx

from app.lib.media_providers.provider_spec import KindSpec, ProviderHit, ProviderSearchFailed, ProviderSpec
from app.lib.media_providers.read_path import read_path


class SearchProvider:
    def __init__(self, client: httpx.Client | None = None):
        self.client = client

    def execute(self, spec: ProviderSpec, kind: str, query: str, page: int = 1, per_page: int = 20) -> list[ProviderHit]:
        kind_spec = spec.kinds.get(kind)
        if kind_spec is None:
            raise ProviderSearchFailed(f"este banco não busca {kind}")
        url = (kind_spec.url.replace("{query}", quote(query)).replace("{page}", str(page))
               .replace("{per_page}", str(per_page)))
        credential = spec.auth_format.replace("{key}", spec.key)
        headers = {spec.auth_name: credential} if spec.auth_in == "header" else {}
        if spec.auth_in == "query":
            url += ("&" if "?" in url else "?") + urlencode({spec.auth_name: credential})
        client = self.client or httpx.Client(timeout=20, follow_redirects=True)
        try:
            response = client.get(url, headers=headers)
        except httpx.HTTPError as error:
            raise ProviderSearchFailed(f"sem resposta: {error}") from error
        finally:
            if self.client is None:
                client.close()
        if response.status_code in (401, 403):
            raise ProviderSearchFailed(f"chave recusada ({response.status_code})")
        if response.status_code >= 400:
            raise ProviderSearchFailed(f"erro {response.status_code}: {response.text[:200]}")
        try:
            data = response.json()
        except ValueError as error:
            raise ProviderSearchFailed("a resposta não é JSON") from error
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
            preview=self._text(item, spec.preview), title=self._text(item, spec.title),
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
