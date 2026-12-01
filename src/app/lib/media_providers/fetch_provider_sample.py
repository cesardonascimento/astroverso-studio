import json
from typing import Any

import httpx

from app.lib.media_providers.provider_spec import ProviderSpec
from app.lib.media_providers.request_json import request_json

MAX_ITEMS = 2
MAX_CHARS = 8000


class FetchProviderSample:
    def __init__(self, client: httpx.Client | None = None):
        self.client = client

    def execute(self, spec: ProviderSpec, kind: str, query: str) -> str:
        data = request_json(self.client, spec, kind, query, 1, MAX_ITEMS)
        return json.dumps(self._trim(data), ensure_ascii=False, indent=1)[:MAX_CHARS]

    def _trim(self, value: Any) -> Any:
        if isinstance(value, list):
            return [self._trim(item) for item in value[:MAX_ITEMS]]
        if isinstance(value, dict):
            return {key: self._trim(item) for key, item in value.items()}
        return value
