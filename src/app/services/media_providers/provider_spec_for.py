from app.config import settings
from app.lib.crypto import DecryptText
from app.lib.media_providers import KindSpec, ProviderSpec
from app.models import MediaProvider
from app.services.media_providers.provider_form import InvalidProvider, ProviderForm, parse_kinds, validate_auth


def spec_from_form(form: ProviderForm, saved: MediaProvider | None = None) -> ProviderSpec:
    validate_auth(form)
    key = form.api_key.strip() or (saved_key(saved) if saved else "")
    if not key:
        raise InvalidProvider("Falta a chave da API.")
    kinds = {kind: KindSpec(**spec) for kind, spec in parse_kinds(form.kinds).items()}
    return ProviderSpec(key, form.auth_in, form.auth_name.strip(), form.auth_format.strip(), kinds)


def spec_of(provider: MediaProvider) -> ProviderSpec:
    kinds = {kind: KindSpec(**spec) for kind, spec in provider.kinds.items()}
    return ProviderSpec(saved_key(provider), provider.auth_in, provider.auth_name, provider.auth_format, kinds)


def saved_key(provider: MediaProvider) -> str:
    return DecryptText(settings().secret_key).execute(provider.api_key) or "" if provider.api_key else ""
