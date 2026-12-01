import re
import unicodedata
from pathlib import PurePosixPath
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MediaItem, MediaState
from app.services.acervo.acervo_path import KINDS

DEFAULT_SUFFIX = {"video": ".mp4", "image": ".jpg", "audio": ".mp3"}


def slug(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-") or "banco"


def provider_file_stem(provider_name: str, hit_id: str) -> str:
    return f"{slug(provider_name)}-{slug(hit_id)}"


def provider_file_suffix(download_url: str, kind: str) -> str:
    suffix = PurePosixPath(urlparse(download_url).path).suffix.lower()
    return suffix if suffix in KINDS.get(kind, set()) else DEFAULT_SUFFIX[kind]


def search_folder(query: str) -> str:
    cleaned = re.sub(r"[\\/]+", " ", query).strip()
    return re.sub(r"\s+", " ", cleaned)[:60] or "sem busca"


def imported_items(session: Session, stems: list[str]) -> dict[str, MediaItem]:
    if not stems:
        return {}
    pattern = "(^|/)(" + "|".join(re.escape(stem) for stem in stems) + r")\.[^./]+$"
    items = session.scalars(select(MediaItem).where(MediaItem.state != MediaState.FAILED,
                                                    MediaItem.path.op("~")(pattern)))
    return {item.path.rsplit("/", 1)[-1].rsplit(".", 1)[0]: item for item in items}
