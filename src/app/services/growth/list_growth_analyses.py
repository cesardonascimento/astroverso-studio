from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import GrowthAnalysis


class ListGrowthAnalyses:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, limit: int = 50) -> list[GrowthAnalysis]:
        return list(self.session.scalars(select(GrowthAnalysis).order_by(GrowthAnalysis.id.desc()).limit(limit)))
