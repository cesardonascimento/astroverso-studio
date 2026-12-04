from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    width: float
    height: float


FULL = Box(0, 0, 1, 1)


@dataclass
class Canvas:
    width: int
    height: int
    color: str = "#000000"


@dataclass
class PictureLayer:
    image: Image.Image
    box: Box = FULL
    fit: str = "cover"
    horizontal: str = "center"
    vertical: str = "center"
    blur: float = 0
    darken: float = 0
    outline: float = 0
    outline_color: str = "#FFFFFF"
    rim: float = 0
    rim_color: str = "#FFFFFF"
    shadow: float = 0
    role: str = ""


@dataclass
class GradientLayer:
    start: str
    end: str
    box: Box = FULL
    direction: str = "diagonal"


@dataclass
class TextLayer:
    words: list[str]
    font: Path
    box: Box
    color: str = "#FFFFFF"
    highlight_color: str = "#FFE500"
    highlighted: set[int] = field(default_factory=set)
    outline_color: str = "#000000"
    outline: float = 0.08
    shadow: float = 0.05
    align: str = "left"
    vertical: str = "center"
    max_lines: int = 3
    line_spacing: float = 1.0


@dataclass
class ShapeLayer:
    kind: str
    box: Box
    color: str
    width: float = 0.012
    direction: str = "right"


@dataclass
class LabelLayer:
    kind: str
    text: str
    font: Path
    box: Box
    fill: str = "#E62117"
    color: str = "#FFFFFF"
    tag: str = ""
    tag_fill: str = "#FFFFFF"
    tag_color: str = "#000000"
    align: str = "center"


@dataclass
class FinishLayer:
    contrast: float = 1.0
    saturation: float = 1.0
    vignette: float = 0
    sharpen: float = 0
