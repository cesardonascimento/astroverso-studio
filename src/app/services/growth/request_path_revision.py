import copy

from sqlalchemy.orm import Session

from app.models import GrowthAnalysis, GrowthState
from app.services.growth.invalid_growth import InvalidGrowth
from app.services.jobs import EnqueueJob

REVISE_PATH_STEP = "growth.revise_path"


class RequestPathRevision:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, analysis_id: int, goal: str, request: str, web_searches: str) -> None:
        analysis = self.session.get(GrowthAnalysis, analysis_id)
        if analysis is None or analysis.state != GrowthState.DONE:
            raise InvalidGrowth("a análise não está pronta")
        if not request.strip():
            raise InvalidGrowth("diga o que mudar no caminho")
        searches = str(web_searches).strip() or "0"
        if not searches.isdigit() or int(searches) > 10:
            raise InvalidGrowth("buscas: use um número de 0 a 10")
        paths = copy.deepcopy(analysis.paths)
        if any(path.get("revising") for path in paths):
            raise InvalidGrowth("já tem um caminho sendo ajustado nesta análise")
        path = next((item for item in paths if item["goal"] == goal), None)
        if path is None:
            raise InvalidGrowth(f"a análise não tem o caminho {goal}")
        path["revising"] = {"request": request.strip(), "web_searches": int(searches)}
        path.pop("revision_error", None)
        analysis.paths = paths
        EnqueueJob(self.session).execute(analysis.instance, None, REVISE_PATH_STEP, growth_analysis_id=analysis.id)
