from sqlalchemy.orm import Session

from app.models import GrowthAnalysis


class GetGrowthAnalysis:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, analysis_id: int) -> GrowthAnalysis:
        analysis = self.session.get(GrowthAnalysis, analysis_id)
        if analysis is None:
            raise LookupError(f"análise {analysis_id} não encontrada")
        return analysis
