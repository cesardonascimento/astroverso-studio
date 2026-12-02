from dataclasses import dataclass, field
from pathlib import Path

from app.lib.ffmpeg import SubtitleStyle


@dataclass
class Strategy:
    network: str
    name: str
    description: str
    text: str


@dataclass
class ThumbnailSpec:
    width: int
    height: int
    min_width: int
    max_bytes: int
    formats: list[str]
    guidance: str


@dataclass
class Network:
    id: str
    name: str
    min_duration_s: int
    max_duration_s: int
    hashtags: str
    caption: str
    subtitle_preset: str
    layout: str
    guidance: str
    setup: str = ""
    thumbnail: ThumbnailSpec | None = None
    strategies: list[Strategy] = field(default_factory=list)


@dataclass
class SubtitlePreset:
    name: str
    description: str
    style: SubtitleStyle


@dataclass
class ThumbnailFont:
    name: str
    path: Path


@dataclass
class ThumbnailStyle:
    id: str
    title: str
    description: str
    algorithms: list[str]
    font: str
    composition: str
    evidence: str
    text_color: str
    highlight_color: str
    accent_color: str
    layout: dict
    guidance: str


AUTO_STRATEGY = "auto"
