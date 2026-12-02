from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MediaItem
from app.services.acervo.search_acervo import AcervoQuery, SearchAcervo

LIMIT = 12


class FindSourceVideos:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, query: str) -> list[MediaItem]:
        if query.strip():
            return [hit.item for hit in SearchAcervo(self.session).execute(AcervoQuery(text=query, kind="video"),
                                                                            limit=LIMIT)]
        return list(self.session.scalars(select(MediaItem).where(MediaItem.kind == "video")
                                         .order_by(MediaItem.id.desc()).limit(LIMIT)))
