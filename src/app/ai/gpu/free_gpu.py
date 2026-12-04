import httpx

RELEASE_TIMEOUT = httpx.Timeout(30, connect=3)


class FreeGpu:
    def __init__(self, urls: list[str], transport: httpx.BaseTransport | None = None):
        self.urls = urls
        self.transport = transport

    def execute(self) -> None:
        for url in self.urls:
            try:
                with httpx.Client(base_url=url, timeout=RELEASE_TIMEOUT, transport=self.transport) as client:
                    client.post("/release")
            except httpx.HTTPError:
                continue
