from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.models import GrowthAnalysis, GrowthState
from app.services.growth.build_growth_context import BuildGrowthContext
from app.services.growth.draft_paths import PATHS_STEP, DraftPaths
from app.services.growth.find_precedents import PRECEDENTS_STEP, FindPrecedents
from app.services.jobs import EnqueueJob


class RunGrowthAnalysis:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, analysis: GrowthAnalysis, step: str) -> str:
        if step == PRECEDENTS_STEP:
            context = BuildGrowthContext(self.session).execute()
            analysis.context = {**context.data, "warnings": context.warnings}
            message = FindPrecedents(self.session).execute(analysis)
            EnqueueJob(self.session).execute(analysis.instance, None, PATHS_STEP, growth_analysis_id=analysis.id)
            return message
        message = DraftPaths(self.session).execute(analysis)
        analysis.state = GrowthState.DONE if analysis.paths else GrowthState.FAILED
        analysis.last_error = None if analysis.paths else "o Claude não devolveu nenhum caminho válido"
        analysis.finished_at = datetime.now(UTC)
        return message
