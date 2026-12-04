from dataclasses import dataclass

import httpx

HEALTH_TIMEOUT = httpx.Timeout(3)


@dataclass(frozen=True)
class WhisperStatus:
    ready: bool
    reason: str
    model: str = ""
    compute_type: str = ""


class CheckWhisper:
    def __init__(self, url: str, transport: httpx.BaseTransport | None = None):
        self.url = url
        self.transport = transport

    def execute(self) -> WhisperStatus | None:
        try:
            with httpx.Client(base_url=self.url, timeout=HEALTH_TIMEOUT, transport=self.transport) as client:
                body = client.get("/health").raise_for_status().json()
        except httpx.HTTPError:
            return None
        return WhisperStatus(body["ready"], body["reason"], body.get("model", ""), body.get("compute_type", ""))
