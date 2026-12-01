from sqlalchemy.orm import Session

from app.config import settings
from app.models import MediaState
from app.services.acervo.acervo_path import InvalidAcervoItem
from app.services.acervo.find_moments import MIN_SECONDS, MOMENTS_STEP, has_moments
from app.services.acervo.get_media_item import GetMediaItem
from app.services.acervo.request_description import WAITING
from app.services.jobs import EnqueueJob


class RequestMoments:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, path: str) -> bool:
        item = GetMediaItem(self.session).execute(path)
        if item is not None and item.state in WAITING:
            return False
        if item is None or item.state != MediaState.DONE:
            raise InvalidAcervoItem("descreva o arquivo antes de marcar os momentos")
        if not has_moments(item):
            raise InvalidAcervoItem(f"só vídeos com mais de {MIN_SECONDS} s têm momentos")
        item.state = MediaState.PENDING
        item.last_error = None
        EnqueueJob(self.session).execute(settings().instance_name, None, MOMENTS_STEP, media_item_id=item.id)
        return True
