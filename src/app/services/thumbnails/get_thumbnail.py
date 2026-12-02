from sqlalchemy.orm import Session

from app.models import Thumbnail


class GetThumbnail:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, thumbnail_id: int) -> Thumbnail:
        thumbnail = self.session.get(Thumbnail, thumbnail_id)
        if thumbnail is None:
            raise LookupError(f"thumb {thumbnail_id} não encontrada")
        return thumbnail
