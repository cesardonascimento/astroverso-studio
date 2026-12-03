from dataclasses import dataclass, field

from app.services.settings import studio_settings
from app.services.studies.invalid_study import InvalidStudy

MODELS = {
    "claude-haiku-5-5": "Haiku 5.5 · mais barato",
    "claude-sonnet-5-5": "Sonnet 5.5 · equilibrado",
    "claude-opus-5-5": "Opus 5.5 · mais caprichado",
}
EFFORTS = {"low": "baixo", "medium": "médio", "high": "alto"}


@dataclass(frozen=True)
class NumberParameter:
    name: str
    label: str
    hint: str
    minimum: int
    maximum: int


NUMBER_PARAMETERS = {
    "web_searches": NumberParameter("web_searches", "Máximo de buscas",
                                    "US$ 0,01 cada, mais a leitura dos trechos que cada busca traz.", 1, 30),
    "country_searches": NumberParameter("country_searches", "Buscas por país",
                                        "Para o perfil de cada país: público, crescimento e tendência.", 1, 15),
    "comparison_searches": NumberParameter("comparison_searches", "Buscas da comparação de valor",
                                           "Uma pesquisa só, para todos os países: tabelas de CPM e RPM.", 1, 15),
    "topic_count": NumberParameter("topic_count", "Assuntos por pesquisa",
                                   "Quantos assuntos trazer do país e de cada rede.", 3, 20),
    "trend_searches": NumberParameter("trend_searches", "Buscas do que está em alta no país",
                                      "Notícias, buscas populares e assuntos falados nas redes sociais.", 1, 15),
    "network_trend_searches": NumberParameter("network_trend_searches", "Buscas por rede",
                                              "Hashtags, sons e vídeos em alta de cada rede marcada.", 1, 15),
    "category_searches": NumberParameter("category_searches", "Buscas do valor das categorias",
                                         "Uma pesquisa só: quanto pagam os nichos dos assuntos achados.", 1, 15),
    "niche_searches": NumberParameter("niche_searches", "Buscas por país",
                                      "Valor, redes e assuntos do nicho em cada país.", 1, 15),
    "country_count": NumberParameter("country_count", "Países a achar",
                                     "Só em Achar os melhores: quantos países o Claude escolhe.", 1, 5),
    "choose_searches": NumberParameter("choose_searches", "Buscas da escolha dos países",
                                       "Só em Achar os melhores: uma pesquisa para escolher os países.", 1, 15),
    "web_pages": NumberParameter("web_pages", "Páginas lidas por pesquisa",
                                 "Ler a página inteira que a busca achou (relatórios, tabelas). Sem taxa, só a "
                                 "leitura. 0 desliga.", 0, 10),
}


@dataclass
class StudyParameters:
    model: str
    effort: str
    numbers: dict[str, int] = field(default_factory=dict)


class ReadStudyParameters:
    def execute(self, names: list[str], values: dict[str, str] | None = None,
                defaults: dict[str, int] | None = None) -> StudyParameters:
        config = studio_settings()
        values = values or {}
        defaults = {"web_searches": config.study_web_searches, **(defaults or {})}
        model = values.get("model") or config.study_model
        effort = values.get("effort") or config.study_effort
        if model not in MODELS:
            raise InvalidStudy(f"modelo desconhecido: {model}")
        if effort not in EFFORTS:
            raise InvalidStudy(f"esforço desconhecido: {effort}")
        return StudyParameters(model=model, effort=effort,
                               numbers={name: self._number(name, values.get(name, ""), defaults) for name in names})

    def _number(self, name: str, value: str, defaults: dict[str, int]) -> int:
        parameter = NUMBER_PARAMETERS[name]
        text = str(value).strip() or str(defaults.get(name, parameter.minimum))
        if not text.isdigit() or not parameter.minimum <= int(text) <= parameter.maximum:
            raise InvalidStudy(f"{parameter.label}: use um número de {parameter.minimum} a {parameter.maximum}")
        return int(text)
