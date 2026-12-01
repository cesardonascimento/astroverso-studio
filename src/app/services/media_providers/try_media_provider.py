from sqlalchemy.orm import Session

from app.dependencies import search_provider
from app.lib.media_providers import ProviderHit
from app.models import MediaProvider
from app.services.media_providers.provider_form import ProviderForm
from app.services.media_providers.provider_spec_for import spec_from_form


class TryMediaProvider:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, form: ProviderForm, provider_id: int | None, kind: str, query: str) -> list[ProviderHit]:
        saved = self.session.get(MediaProvider, provider_id) if provider_id else None
        return search_provider().execute(spec_from_form(form, saved), kind, query.strip() or "nature", per_page=8)
