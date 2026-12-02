from sqlalchemy.orm import Session

from app.services.thumbnails.get_thumbnail import GetThumbnail


class ChooseVariant:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, thumbnail_id: int, variant: int) -> None:
        version = GetThumbnail(self.session).execute(thumbnail_id).version
        if version is None or not 1 <= variant <= len(version.variants):
            raise LookupError("variante não encontrada")
        version.chosen = variant
