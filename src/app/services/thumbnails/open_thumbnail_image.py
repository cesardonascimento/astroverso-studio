from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import read_object
from app.lib.storage import ObjectStream
from app.models import ThumbnailVersion


class OpenThumbnailImage:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, thumbnail_id: int, version_number: int, variant: int, mini: bool) -> ObjectStream:
        query = select(ThumbnailVersion).where(ThumbnailVersion.thumbnail_id == thumbnail_id,
                                               ThumbnailVersion.version == version_number)
        version = self.session.scalars(query).first()
        if version is None or not 1 <= variant <= len(version.variants):
            raise LookupError("imagem não encontrada")
        chosen = version.variants[variant - 1]
        return read_object().execute(chosen["preview_key" if mini else "image_key"])
