import io
from typing import Callable

import httpx
from PIL import Image

from app.lib.tools import GpuBusy

SEGMENT_TIMEOUT = httpx.Timeout(600, connect=5)


class SegmentUnavailable(RuntimeError):
    pass


class SegmentObjects:
    def __init__(self, url: str, take_gpu: Callable[[], None] | None = None,
                 transport: httpx.BaseTransport | None = None):
        self.url = url
        self.take_gpu = take_gpu
        self.transport = transport

    def execute(self, image: Image.Image, query: str) -> Image.Image | None:
        if self.take_gpu is not None:
            self.take_gpu()
        buffer = io.BytesIO()
        image.convert("RGB").save(buffer, "PNG")
        try:
            with httpx.Client(base_url=self.url, timeout=SEGMENT_TIMEOUT, transport=self.transport) as client:
                response = client.post("/segment", files={"image": ("image.png", buffer.getvalue(), "image/png")},
                                       data={"query": query})
        except httpx.TransportError as error:
            raise SegmentUnavailable(f"a ferramenta de recorte de objetos não respondeu ({error})") from error
        if response.status_code == 409:
            raise GpuBusy(response.json().get("detail", "GPU ocupada"))
        if response.status_code in (404, 422):
            return None
        response.raise_for_status()
        return Image.open(io.BytesIO(response.content)).convert("RGBA")
