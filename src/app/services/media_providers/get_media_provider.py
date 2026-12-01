from sqlalchemy.orm import Session

from app.models import MediaProvider


class GetMediaProvider:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, provider_id: int) -> MediaProvider:
        provider = self.session.get(MediaProvider, provider_id)
        if provider is None:
            raise LookupError("banco de mídia não encontrado")
        return provider
