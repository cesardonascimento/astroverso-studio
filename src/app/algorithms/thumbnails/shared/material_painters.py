from PIL import Image

from app.ai.image_api import ImageApi, ImageApiRequest
from app.ai.imagegen import GenerateImage
from app.algorithms.thumbnails.base import ThumbnailContext
from app.dependencies import spending_guard
from app.models import LlmCall

IMAGE_API_STEP = "image_api"


class LocalPainter:
    key = "z-image"
    label = "Z-Image-Turbo"

    def __init__(self, generator: GenerateImage):
        self.generator = generator

    def execute(self, prompt: str, seed: int) -> Image.Image:
        return self.generator.execute(prompt, seed=seed)


class ApiPainter:
    def __init__(self, api: ImageApi, context: ThumbnailContext):
        self.api = api
        self.context = context
        self.key = api.model
        self.label = api.model

    def execute(self, prompt: str, seed: int) -> Image.Image:
        spending_guard()
        result = self.api.execute(ImageApiRequest(prompt))
        thumbnail = self.context.thumbnail
        self.context.session.add(LlmCall(thumbnail_id=thumbnail.id, step=IMAGE_API_STEP, model=result.model,
                                         cost_usd=result.cost_usd, ok=True))
        thumbnail.cost_usd = (thumbnail.cost_usd or 0) + result.cost_usd
        return result.image
