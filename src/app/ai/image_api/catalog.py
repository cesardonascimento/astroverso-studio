from collections.abc import Callable
from dataclasses import dataclass

from app.ai.image_api.gemini_images import GeminiImages
from app.ai.image_api.image_api import ImageApi


@dataclass(frozen=True)
class ImageApiOption:
    label: str
    models: dict[str, str]
    build: Callable[[str, str], ImageApi]


IMAGE_APIS = {
    "nano-banana": ImageApiOption(
        "Nano Banana (Google Gemini)",
        {"gemini-nano-banana-2.1": "Nano Banana 2.1 (US$ 0,05 por imagem 2K)",
         "gemini-3.1-flash-image": "Nano Banana 2 (US$ 0,10 por imagem 2K)",
         "gemini-3-pro-image": "Nano Banana Pro (US$ 0,13 por imagem 2K)"},
        lambda api_key, model: GeminiImages(api_key, model)),
}
DEFAULT_IMAGE_MODEL = "gemini-nano-banana-2.1"
