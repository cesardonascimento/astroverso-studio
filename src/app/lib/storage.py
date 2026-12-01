from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime


@dataclass
class ObjectStream:
    chunks: Iterator[bytes]
    content_type: str
    content_length: int
    content_range: str | None
    total_size: int


@dataclass(frozen=True)
class FolderEntry:
    name: str
    folder: bool
    size: int = 0
    modified: datetime | None = None
