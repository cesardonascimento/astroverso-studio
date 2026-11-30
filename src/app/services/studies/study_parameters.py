from dataclasses import dataclass

from app.config import settings
from app.services.studies.invalid_study import InvalidStudy

MODELS = {
    "claude-haiku-5-5": "Haiku 5.5 · mais barato",
    "claude-sonnet-5-5": "Sonnet 5.5 · equilibrado",
    "claude-opus-5-5": "Opus 5.5 · mais caprichado",
}
EFFORTS = {"low": "baixo", "medium": "médio", "high": "alto"}
WEB_SEARCH_LIMITS = (1, 30)


@dataclass
class StudyParameters:
    model: str
    web_searches: int
    effort: str


class ReadStudyParameters:
    def execute(self, model: str = "", web_searches: str = "", effort: str = "",
                default_web_searches: int | None = None) -> StudyParameters:
        config = settings()
        model = model or config.study_model
        effort = effort or config.study_effort
        if model not in MODELS:
            raise InvalidStudy(f"modelo desconhecido: {model}")
        if effort not in EFFORTS:
            raise InvalidStudy(f"esforço desconhecido: {effort}")
        searches = str(web_searches).strip() or str(default_web_searches or config.study_web_searches)
        if not searches.isdigit() or not WEB_SEARCH_LIMITS[0] <= int(searches) <= WEB_SEARCH_LIMITS[1]:
            raise InvalidStudy(f"buscas: use um número de {WEB_SEARCH_LIMITS[0]} a {WEB_SEARCH_LIMITS[1]}")
        return StudyParameters(model=model, web_searches=int(searches), effort=effort)
