from dataclasses import dataclass

import httpx

HEALTH_TIMEOUT = httpx.Timeout(3)


@dataclass(frozen=True)
class GpuStatus:
    name: str
    total_mb: int
    free_mb: int
    capability: str | None


@dataclass(frozen=True)
class CutoutStatus:
    model: str
    device: str
    reason: str
    gpu: GpuStatus | None


class CheckCutout:
    def __init__(self, url: str, transport: httpx.BaseTransport | None = None):
        self.url = url
        self.transport = transport

    def execute(self) -> CutoutStatus | None:
        try:
            with httpx.Client(base_url=self.url, timeout=HEALTH_TIMEOUT, transport=self.transport) as client:
                body = client.get("/health").raise_for_status().json()
        except httpx.HTTPError:
            return None
        gpu = GpuStatus(**body["gpu"]) if body.get("gpu") else None
        return CutoutStatus(body["model"], body["device"], body["reason"], gpu)
