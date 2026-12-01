from pathlib import Path, PurePosixPath

from app.models import MediaItem
from app.services.acervo.acervo_path import join, open_storage


def fetch_media_file(item: MediaItem, folder: Path) -> Path:
    storage = open_storage()
    return storage.download.execute(join(storage.root, item.path),
                                    folder / f"arquivo{PurePosixPath(item.path).suffix.lower()}")
