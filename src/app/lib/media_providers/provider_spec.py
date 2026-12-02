from dataclasses import dataclass, field
from typing import Literal

KINDS = ("video", "image", "audio")


@dataclass(frozen=True)
class KindSpec:
    url: str
    results: str
    id: str
    download: str
    preview: str = ""
    clip: str = ""
    title: str = ""
    author: str = ""
    width: str = ""
    height: str = ""
    duration: str = ""
    page: str = ""


@dataclass(frozen=True)
class ProviderSpec:
    key: str
    auth_in: Literal["header", "query"]
    auth_name: str
    auth_format: str
    kinds: dict[str, KindSpec] = field(default_factory=dict)


@dataclass(frozen=True)
class ProviderHit:
    id: str
    kind: str
    download: str
    preview: str = ""
    clip: str = ""
    title: str = ""
    author: str = ""
    width: int | None = None
    height: int | None = None
    duration: float | None = None
    page: str = ""


class ProviderSearchFailed(RuntimeError):
    pass
