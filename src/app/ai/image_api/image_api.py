from dataclasses import dataclass, field
from decimal import Decimal
from typing import Protocol

from PIL import Image


class ImageApiUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class ImageApiRequest:
    prompt: str
    references: list[Image.Image] = field(default_factory=list)
    aspect_ratio: str = "16:9"
    size: str = "2K"


@dataclass(frozen=True)
class ImageApiResult:
    image: Image.Image
    model: str
    cost_usd: Decimal


class ImageApi(Protocol):
    model: str

    def execute(self, request: ImageApiRequest) -> ImageApiResult: ...
