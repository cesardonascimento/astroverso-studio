from dataclasses import dataclass


@dataclass(frozen=True)
class Feature:
    name: str
    title: str
    link: str
    description: str
    tools: tuple[str, ...]


FEATURES = {
    "generations": Feature("generations", "Gerações", "/generations",
                           "Gera vídeos curtos a partir de um vídeo-fonte: transcreve, escolhe os trechos com o Claude "
                           "e renderiza com legenda.", ("download", "transcribe", "video")),
    "thumbnails": Feature("thumbnails", "Thumbs", "/thumbnails",
                          "Cria thumbs a partir do vídeo: transcreve, escolhe os quadros com o Claude e recorta a "
                          "pessoa.", ("transcribe", "cutout", "video")),
}
