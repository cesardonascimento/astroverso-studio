import re

from app.dependencies import read_object
from app.lib.storage import ObjectStream

FRAME_NAME = re.compile(r"[\w.-]+-mini\.jpg")


class OpenThumbnailFrame:
    def execute(self, thumbnail_id: int, name: str) -> ObjectStream:
        if not FRAME_NAME.fullmatch(name):
            raise LookupError("quadro não encontrado")
        return read_object().execute(f"thumbnails/{thumbnail_id}/takes/{name}")
