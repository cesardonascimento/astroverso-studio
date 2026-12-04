from typing import Callable

import httpx
from PIL import Image

from app.ai.imagegen.edit_image import post_image


class GenerateImage:
    def __init__(self, url: str, take_gpu: Callable[[], None] | None = None,
                 transport: httpx.BaseTransport | None = None):
        self.url = url
        self.take_gpu = take_gpu
        self.transport = transport

    def execute(self, prompt: str, width: int = 1344, height: int = 768, seed: int = 0) -> Image.Image:
        if self.take_gpu is not None:
            self.take_gpu()
        return post_image(self.url, "/generate", self.transport, None,
                          {"prompt": prompt, "width": str(width), "height": str(height), "seed": str(seed)})
