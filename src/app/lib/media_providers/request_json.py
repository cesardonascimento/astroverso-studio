from typing import Any
from urllib.parse import quote, urlencode

import httpx

from app.lib.media_providers.provider_spec import ProviderSearchFailed, ProviderSpec


def request_json(client: httpx.Client | None, spec: ProviderSpec, kind: str, query: str, page: int,
                 per_page: int) -> Any:
    kind_spec = spec.kinds.get(kind)
    if kind_spec is None:
        raise ProviderSearchFailed(f"este banco não busca {kind}")
    url = (kind_spec.url.replace("{query}", quote(query)).replace("{page}", str(page))
           .replace("{per_page}", str(per_page)))
    credential = spec.auth_format.replace("{key}", spec.key)
    headers = {spec.auth_name: credential} if spec.auth_in == "header" else {}
    if spec.auth_in == "query":
        url += ("&" if "?" in url else "?") + urlencode({spec.auth_name: credential})
    own = client or httpx.Client(timeout=20, follow_redirects=True)
    try:
        response = own.get(url, headers=headers)
    except httpx.HTTPError as error:
        raise ProviderSearchFailed(f"sem resposta: {error}") from error
    finally:
        if client is None:
            own.close()
    if response.status_code in (401, 403):
        raise ProviderSearchFailed(f"chave recusada ({response.status_code})")
    if response.status_code >= 400:
        raise ProviderSearchFailed(f"erro {response.status_code}: {response.text[:200]}")
    try:
        return response.json()
    except ValueError as error:
        raise ProviderSearchFailed("a resposta não é JSON") from error
