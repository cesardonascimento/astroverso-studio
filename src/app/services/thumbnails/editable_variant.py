from sqlalchemy.orm import Session

from app.algorithms.thumbnails import get_thumbnail_algorithm
from app.models import Thumbnail, ThumbnailState
from app.services.thumbnails.create_thumbnail import InvalidThumbnail
from app.services.thumbnails.get_thumbnail import GetThumbnail


class EditableVariant:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, thumbnail_id: int, number: int, step: str) -> tuple[Thumbnail, dict]:
        thumbnail = GetThumbnail(self.session).execute(thumbnail_id)
        version = thumbnail.version
        if thumbnail.state != ThumbnailState.READY or version is None:
            raise InvalidThumbnail("só dá para alterar uma thumb pronta")
        if not 1 <= number <= len(version.variants):
            raise LookupError("variante não encontrada")
        try:
            get_thumbnail_algorithm(thumbnail.algorithm).step_named(step)
        except LookupError as error:
            raise InvalidThumbnail("este algoritmo de thumb não tem essa alteração") from error
        return thumbnail, version.variants[number - 1]
