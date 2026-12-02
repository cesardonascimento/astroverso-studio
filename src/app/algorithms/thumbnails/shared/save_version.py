from sqlalchemy.orm import Session

from app.models import Thumbnail, ThumbnailState, ThumbnailVersion


class SaveVersion:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, thumbnail: Thumbnail, variants: list[dict], kind: str, request: str | None = None,
                chosen: int | None = None) -> ThumbnailVersion:
        number = thumbnail.current_version + 1
        version = ThumbnailVersion(thumbnail_id=thumbnail.id, version=number, kind=kind, request=request,
                                   variants=variants, chosen=chosen)
        self.session.add(version)
        thumbnail.current_version = number
        thumbnail.state = ThumbnailState.READY
        return version
