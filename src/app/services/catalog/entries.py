from dataclasses import dataclass, field

from app.lib.ffmpeg import SubtitleStyle


@dataclass
class Strategy:
    network: str
    name: str
    description: str
    text: str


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
    thumbnails: bool = False
    strategies: list[Strategy] = field(default_factory=list)


@dataclass
class SubtitlePreset:
    name: str
    description: str
    style: SubtitleStyle


@dataclass
class ThumbnailStyle:
    id: str
    title: str
    description: str
    method: str
    composition: str
    evidence: str
    text_color: str
    highlight_color: str
    accent_color: str
    layout: dict
    guidance: str


AUTO_STRATEGY = "auto"
