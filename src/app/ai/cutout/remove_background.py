import io
from dataclasses import dataclass
from typing import Callable

import httpx
from PIL import Image

from app.lib.tools import GpuBusy

CUTOUT_TIMEOUT = httpx.Timeout(600, connect=5)
MARGIN = 0.02


class CutoutUnavailable(RuntimeError):
    pass


@dataclass
class Cutout:
    image: Image.Image
    coverage: float


class RemoveBackground:
    def __init__(self, url: str, take_gpu: Callable[[], None] | None = None, transport: httpx.BaseTransport | None = None):
        self.url = url
        self.take_gpu = take_gpu
        self.transport = transport

    def execute(self, image: Image.Image) -> Cutout:
        if self.take_gpu is not None:
            self.take_gpu()
        cut = self._remove(image)
        alpha = cut.getchannel("A")
        coverage = sum(alpha.histogram()[128:]) / (alpha.width * alpha.height)
        return Cutout(image=self._crop(cut), coverage=coverage)

    def _remove(self, image: Image.Image) -> Image.Image:
        buffer = io.BytesIO()
        image.convert("RGB").save(buffer, "PNG")
        try:
            with httpx.Client(base_url=self.url, timeout=CUTOUT_TIMEOUT, transport=self.transport) as client:
                response = client.post("/cutout", files={"image": ("frame.png", buffer.getvalue(), "image/png")})
        except httpx.TransportError as error:
            raise CutoutUnavailable(f"a ferramenta de recorte não respondeu ({error})") from error
        if response.status_code == 409:
            raise GpuBusy(response.json().get("detail", "GPU ocupada"))
        response.raise_for_status()
        return Image.open(io.BytesIO(response.content)).convert("RGBA")

    def _crop(self, cut: Image.Image) -> Image.Image:
        box = cut.getchannel("A").point(lambda value: 255 if value > 16 else 0).getbbox()
        if box is None:
            return cut
        margin_x, margin_y = round(cut.width * MARGIN), round(cut.height * MARGIN)
        return cut.crop((max(box[0] - margin_x, 0), max(box[1] - margin_y, 0), min(box[2] + margin_x, cut.width),
                         min(box[3] + margin_y, cut.height)))
