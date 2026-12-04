from dataclasses import dataclass

import httpx

from app.lib.tools.tool import Tool

HEALTH_TIMEOUT = httpx.Timeout(3)


@dataclass(frozen=True)
class GpuStatus:
    name: str
    total_mb: int
    free_mb: int
    capability: str | None


@dataclass(frozen=True)
class ToolStatus:
    tool: Tool
    online: bool
    ready: bool = False
    engine: str = ""
    model: str = ""
    device: str = ""
    precision: str = ""
    reason: str = ""
    gpu: GpuStatus | None = None


class CheckTool:
    def __init__(self, transport: httpx.BaseTransport | None = None):
        self.transport = transport

    def execute(self, tool: Tool) -> ToolStatus:
        try:
            with httpx.Client(base_url=tool.url, timeout=HEALTH_TIMEOUT, transport=self.transport) as client:
                body = client.get("/health").raise_for_status().json()
        except httpx.HTTPError:
            return ToolStatus(tool, online=False, reason=f"não respondeu em {tool.url}")
        try:
            gpu = GpuStatus(**body["gpu"]) if body.get("gpu") else None
            return ToolStatus(tool, online=True, ready=bool(body["ready"]), engine=body.get("tool") or "",
                              model=body.get("model") or "", device=body.get("device") or "",
                              precision=body.get("precision") or "", reason=body.get("reason") or "", gpu=gpu)
        except (KeyError, TypeError, AttributeError):
            return ToolStatus(tool, online=True, reason="respondeu fora do contrato do /health")
