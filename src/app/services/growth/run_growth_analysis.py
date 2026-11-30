from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.models import GrowthAnalysis, GrowthState
from app.services.growth.build_growth_context import BuildGrowthContext


class RunGrowthAnalysis:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, analysis: GrowthAnalysis) -> None:
        context = BuildGrowthContext(self.session).execute()
        analysis.context = {**context.data, "warnings": context.warnings}
        analysis.state = GrowthState.DONE
        analysis.finished_at = datetime.now(UTC)
