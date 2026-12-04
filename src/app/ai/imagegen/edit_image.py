import io
from typing import Callable

import httpx
from PIL import Image

from app.lib.tools import GpuBusy

IMAGEGEN_TIMEOUT = httpx.Timeout(900, connect=5)


class ImagegenUnavailable(RuntimeError):
    pass


def png_bytes(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def post_image(url: str, path: str, transport: httpx.BaseTransport | None, files, data=None) -> Image.Image:
    try:
        with httpx.Client(base_url=url, timeout=IMAGEGEN_TIMEOUT, transport=transport) as client:
            response = client.post(path, files=files, data=data)
    except httpx.TransportError as error:
        raise ImagegenUnavailable(f"a ferramenta de imagem não respondeu ({error})") from error
    if response.status_code == 409:
        raise GpuBusy(response.json().get("detail", "GPU ocupada"))
    if response.status_code == 503:
        raise ImagegenUnavailable(response.json().get("detail", "ferramenta de imagem desligada"))
    response.raise_for_status()
    picture = Image.open(io.BytesIO(response.content))
    picture.load()
    return picture


class EditImage:
    def __init__(self, url: str, take_gpu: Callable[[], None] | None = None,
                 transport: httpx.BaseTransport | None = None):
        self.url = url
        self.take_gpu = take_gpu
        self.transport = transport

    def execute(self, images: list[Image.Image], prompt: str, seed: int = 0) -> Image.Image:
        if self.take_gpu is not None:
            self.take_gpu()
        files = [("images", (f"imagem-{index}.png", png_bytes(image.convert("RGB")), "image/png"))
                 for index, image in enumerate(images)]
        return post_image(self.url, "/edit", self.transport, files, {"prompt": prompt, "seed": str(seed)})
