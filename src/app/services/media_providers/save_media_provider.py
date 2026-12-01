from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.lib.crypto import EncryptText
from app.models import MediaProvider
from app.services.media_providers.provider_form import InvalidProvider, ProviderForm
from app.services.media_providers.provider_spec_for import spec_from_form


class SaveMediaProvider:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, form: ProviderForm, provider_id: int | None = None) -> MediaProvider:
        provider = self.session.get(MediaProvider, provider_id) if provider_id else MediaProvider()
        if provider is None:
            raise LookupError("banco de mídia não encontrado")
        name = form.name.strip()
        if not name:
            raise InvalidProvider("Dê um nome ao banco.")
        clash = self.session.scalar(select(MediaProvider.id).where(MediaProvider.name == name,
                                                                   MediaProvider.id != (provider_id or 0)))
        if clash:
            raise InvalidProvider(f"Já existe um banco chamado {name}.")
        spec = spec_from_form(form, provider if provider_id else None)
        provider.name, provider.active = name, form.active
        provider.auth_in, provider.auth_name, provider.auth_format = spec.auth_in, spec.auth_name, spec.auth_format
        provider.kinds = {kind: {field: value for field, value in vars(kind_spec).items() if value}
                          for kind, kind_spec in spec.kinds.items()}
        if form.api_key.strip():
            provider.api_key = EncryptText(settings().secret_key).execute(form.api_key.strip())
        self.session.add(provider)
        self.session.flush()
        return provider
