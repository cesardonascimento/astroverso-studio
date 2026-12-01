from dataclasses import dataclass

MODELS = ("claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5", "claude-fable-5-2")
EFFORTS = ("low", "medium", "high", "xhigh", "max")


@dataclass(frozen=True)
class SettingField:
    key: str
    label: str
    kind: str = "text"
    secret: bool = False
    choices: tuple[str, ...] = ()
    hint: str = ""


@dataclass(frozen=True)
class SettingGroup:
    title: str
    hint: str
    fields: tuple[SettingField, ...]


CATALOG = (
    SettingGroup("Chaves e contas", "Chaves de APIs e acessos usados pelo studio.", (
        SettingField("anthropic_api_key", "Chave da API da Anthropic", secret=True),
        SettingField("youtube_api_key", "Chave da API do YouTube", secret=True,
                     hint="Opcional: vídeos em alta nos estudos."),
    )),
    SettingGroup("WebDAV", "Pasta de outro PC ou do Nextcloud que recebe os vídeos prontos.", (
        SettingField("webdav_url", "Endereço", hint="Vazio desliga o WebDAV."),
        SettingField("webdav_user", "Usuário"),
        SettingField("webdav_password", "Senha", secret=True),
        SettingField("webdav_dir", "Pasta dos vídeos prontos"),
    )),
    SettingGroup("IA", "Modelos do Claude, esforço e buscas na web de cada tarefa.", (
        SettingField("llm_model", "Modelo das gerações", "model"),
        SettingField("study_model", "Modelo dos estudos", "model"),
        SettingField("study_effort", "Esforço dos estudos", "select", choices=EFFORTS),
        SettingField("study_web_searches", "Buscas na web por estudo", "number"),
        SettingField("growth_model", "Modelo dos planos", "model"),
        SettingField("growth_effort", "Esforço dos planos", "select", choices=EFFORTS),
        SettingField("growth_web_searches", "Buscas na web por plano", "number"),
        SettingField("acervo_model", "Modelo das fichas do acervo", "model"),
    )),
    SettingGroup("Conteúdo", "Idioma dos textos gerados e país onde o criador mora.", (
        SettingField("content_language", "Idioma dos textos", hint="Código do idioma, como pt-BR."),
        SettingField("creator_country", "País do criador", "country"),
    )),
    SettingGroup("Acervo", "Onde fica o material reutilizável nas criações.", (
        SettingField("acervo_storage", "Onde fica", "select", choices=("s3", "webdav")),
        SettingField("acervo_dir", "Pasta do acervo"),
    )),
)


def catalog_fields() -> list[SettingField]:
    return [field for group in CATALOG for field in group.fields]
