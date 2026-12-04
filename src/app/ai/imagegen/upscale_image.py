from typing import Callable

import httpx
from PIL import Image

from app.ai.imagegen.edit_image import png_bytes, post_image


class UpscaleImage:
    def __init__(self, url: str, take_gpu: Callable[[], None] | None = None,
                 transport: httpx.BaseTransport | None = None):
        self.url = url
        self.take_gpu = take_gpu
        self.transport = transport

    def execute(self, image: Image.Image) -> Image.Image:
        if self.take_gpu is not None:
            self.take_gpu()
        return post_image(self.url, "/upscale", self.transport,
                          {"image": ("imagem.png", png_bytes(image), "image/png")})
