import json
from dataclasses import dataclass, fields
from typing import Any

from app.lib.media_providers import KINDS, KindSpec
from app.models import MediaProvider

AUTH_PLACES = ("header", "query")
REQUIRED = ("url", "results", "id", "download")
KIND_FIELDS = tuple(field.name for field in fields(KindSpec))


class InvalidProvider(ValueError):
    pass


@dataclass
class ProviderForm:
    name: str = ""
    api_key: str = ""
    auth_in: str = "header"
    auth_name: str = "Authorization"
    auth_format: str = "{key}"
    kinds: str = ""
    active: bool = True

    @classmethod
    def of(cls, provider: MediaProvider) -> "ProviderForm":
        return cls(provider.name, "", provider.auth_in, provider.auth_name, provider.auth_format,
                   json.dumps(provider.kinds, indent=2, ensure_ascii=False), provider.active)


def parse_kinds(text: str) -> dict[str, dict[str, str]]:
    try:
        data: Any = json.loads(text or "{}")
    except json.JSONDecodeError as error:
        raise InvalidProvider(f"As buscas não são um JSON válido (linha {error.lineno}).") from error
    if not isinstance(data, dict) or not data:
        raise InvalidProvider("As buscas precisam de pelo menos um tipo: " + ", ".join(KINDS) + ".")
    for kind, spec in data.items():
        if kind not in KINDS:
            raise InvalidProvider(f"Tipo desconhecido: {kind}. Use {', '.join(KINDS)}.")
        if not isinstance(spec, dict) or not all(isinstance(value, str) for value in spec.values()):
            raise InvalidProvider(f"A busca de {kind} precisa ser um objeto com textos.")
        unknown = set(spec) - set(KIND_FIELDS)
        if unknown:
            raise InvalidProvider(f"Campo desconhecido em {kind}: {', '.join(sorted(unknown))}.")
        missing = [name for name in REQUIRED if not spec.get(name, "").strip()]
        if missing:
            raise InvalidProvider(f"Falta em {kind}: {', '.join(missing)}.")
        if not spec["url"].startswith(("https://", "http://")) or "{query}" not in spec["url"]:
            raise InvalidProvider(f"A url de {kind} precisa começar com http(s):// e ter {{query}}.")
    return data


def validate_auth(form: ProviderForm) -> None:
    if form.auth_in not in AUTH_PLACES:
        raise InvalidProvider("A chave vai no cabeçalho (header) ou na URL (query).")
    if not form.auth_name.strip():
        raise InvalidProvider("Diga o nome do cabeçalho ou do parâmetro da chave.")
    if "{key}" not in form.auth_format:
        raise InvalidProvider("O formato da chave precisa ter {key}.")
