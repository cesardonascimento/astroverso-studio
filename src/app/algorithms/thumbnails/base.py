from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image
from sqlalchemy.orm import Session

from app.algorithms.thumbnails.shared.look import ThumbnailLook
from app.lib.thumbnail import GradientLayer, PictureLayer, ShapeLayer, TextLayer
from app.models import Thumbnail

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
class ThumbnailContext:
    session: Session
    thumbnail: Thumbnail
    workspace: Path


class ThumbnailStep:
    name: str = ""
    label: str = ""

    def execute(self, context: ThumbnailContext) -> str:
        raise NotImplementedError


@dataclass
class ThumbnailAlgorithm:
    id: str
    name: str
    description: str
    layout: type[ThumbnailLayout]
    steps: list[type[ThumbnailStep]] = field(default_factory=list)

    def step_named(self, name: str) -> type[ThumbnailStep]:
        step = next((item for item in self.steps if item.name == name), None)
        if step is None:
            raise LookupError(f"etapa desconhecida no algoritmo de thumb {self.id}: {name}")
        return step

    def step_after(self, name: str) -> type[ThumbnailStep] | None:
        names = [item.name for item in self.steps]
        position = names.index(name)
        return self.steps[position + 1] if position + 1 < len(self.steps) else None
