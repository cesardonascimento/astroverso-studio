from sqlalchemy.orm import Session

from app.models import Thumbnail, ThumbnailState, ThumbnailVersion


class SaveVersion:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, thumbnail: Thumbnail, variants: list[dict], kind: str, request: str | None = None,
                chosen: int | None = None) -> ThumbnailVersion:
        number = thumbnail.current_version + 1
        version = ThumbnailVersion(version=number, kind=kind, request=request, variants=variants, chosen=chosen)
        thumbnail.versions.append(version)
        thumbnail.current_version = number
        thumbnail.state = ThumbnailState.READY
        return version
