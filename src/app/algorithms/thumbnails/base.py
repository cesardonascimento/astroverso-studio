from dataclasses import dataclass, field

from PIL import Image

from app.algorithms.thumbnails.shared.look import ThumbnailLook
from app.lib.thumbnail import GradientLayer, PictureLayer, ShapeLayer, TextLayer

Layer = PictureLayer | GradientLayer | TextLayer | ShapeLayer


@dataclass
class ThumbnailMaterial:
    text: str
    people: list[Image.Image] = field(default_factory=list)
    frames: list[Image.Image] = field(default_factory=list)


class ThumbnailLayout:
    def execute(self, look: ThumbnailLook, material: ThumbnailMaterial) -> list[Layer]:
        raise NotImplementedError


@dataclass
class ThumbnailAlgorithm:
    id: str
    name: str
    description: str
    layout: type[ThumbnailLayout]
