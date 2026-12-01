from dataclasses import dataclass, field

from app.services.settings import studio_settings
from app.services.growth.invalid_growth import InvalidGrowth
from app.services.studies import EFFORTS, MODELS, NumberParameter

GROWTH_NUMBERS = {
    "videos_per_week": NumberParameter("videos_per_week", "Vídeos por semana que você consegue publicar",
                                       "Somando todas as contas. Os caminhos não passam desse ritmo.", 1, 100),
    "web_searches": NumberParameter("web_searches", "Buscas de precedentes",
                                    "Casos reais e referências de mercado dos nichos mais promissores. US$ 0,01 "
                                    "cada, mais a leitura dos trechos.", 1, 30),
    "web_pages": NumberParameter("web_pages", "Páginas lidas",
                                 "Ler a página inteira de um caso ou relatório. Sem taxa, só a leitura. 0 desliga.",
                                 0, 10),
}


@dataclass
class GrowthParameters:
    model: str
    effort: str
    goals: list[str]
    numbers: dict[str, int] = field(default_factory=dict)


class ReadGrowthParameters:
    def execute(self, goals: list[str], known_goals: list[str], values: dict[str, str] | None = None,
                defaults: dict[str, int] | None = None) -> GrowthParameters:
        config = studio_settings()
        values = values or {}
        defaults = {"web_searches": config.growth_web_searches, **(defaults or {})}
        model = values.get("model") or config.growth_model
        effort = values.get("effort") or config.growth_effort
        if model not in MODELS:
            raise InvalidGrowth(f"modelo desconhecido: {model}")
        if effort not in EFFORTS:
            raise InvalidGrowth(f"esforço desconhecido: {effort}")
        chosen = [key for key in known_goals if key in set(goals)]
        if not chosen:
            raise InvalidGrowth("marque pelo menos um objetivo")
        unknown = sorted(set(goals) - set(known_goals))
        if unknown:
            raise InvalidGrowth(f"objetivo desconhecido: {', '.join(unknown)}")
        numbers = {name: self._number(parameter, values.get(name, ""), defaults)
                   for name, parameter in GROWTH_NUMBERS.items()}
        return GrowthParameters(model=model, effort=effort, goals=chosen, numbers=numbers)

    def _number(self, parameter: NumberParameter, value: str, defaults: dict[str, int]) -> int:
        text = str(value).strip() or str(defaults.get(parameter.name, parameter.minimum))
        if not text.isdigit() or not parameter.minimum <= int(text) <= parameter.maximum:
            raise InvalidGrowth(f"{parameter.label}: use um número de {parameter.minimum} a {parameter.maximum}")
        return int(text)
