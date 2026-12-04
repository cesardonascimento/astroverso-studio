import httpx

from app.lib.tools.tool import Tool

RELEASE_TIMEOUT = httpx.Timeout(30, connect=3)


class TakeGpu:
    def __init__(self, tools: list[Tool], transport: httpx.BaseTransport | None = None):
        self.tools = tools
        self.transport = transport

    def execute(self, name: str) -> None:
        for tool in self.tools:
            if tool.name == name or not tool.uses_gpu:
                continue
            try:
                with httpx.Client(base_url=tool.url, timeout=RELEASE_TIMEOUT, transport=self.transport) as client:
                    client.post("/release")
            except httpx.HTTPError:
                continue
