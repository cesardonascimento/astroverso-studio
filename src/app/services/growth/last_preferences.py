from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import GrowthAnalysis


class LastPreferences:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> str:
        return self.session.scalar(select(GrowthAnalysis.preferences).order_by(GrowthAnalysis.id.desc()).limit(1)) or ""
