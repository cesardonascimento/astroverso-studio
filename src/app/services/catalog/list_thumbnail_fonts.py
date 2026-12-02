import re

from app.config import CONTENT_DIR
from app.services.catalog.entries import ThumbnailFont


class ListThumbnailFonts:
    def execute(self) -> list[ThumbnailFont]:
        directory = CONTENT_DIR / "thumbnails" / "fonts"
        paths = sorted([*directory.glob("*.ttf"), *directory.glob("*.otf")]) if directory.is_dir() else []
        return [ThumbnailFont(name=self._name(path.stem), path=path) for path in paths]

    def _name(self, stem: str) -> str:
        family = stem.split("-")[0]
        return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", family)
