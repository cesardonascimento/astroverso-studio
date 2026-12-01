from sqlalchemy.orm import Session

from app.services.media_providers.get_media_provider import GetMediaProvider


class DeleteMediaProvider:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, provider_id: int) -> str:
        provider = GetMediaProvider(self.session).execute(provider_id)
        self.session.delete(provider)
        self.session.flush()
        return provider.name
