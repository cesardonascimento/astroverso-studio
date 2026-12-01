from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import GrowthAnalysis, GrowthState
from app.services.growth.find_precedents import PRECEDENTS_STEP
from app.services.growth.growth_parameters import GrowthParameters
from app.services.growth.invalid_growth import InvalidGrowth
from app.services.jobs import EnqueueJob


class RequestGrowthAnalysis:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, instance: str, parameters: GrowthParameters, preferences: str = "") -> GrowthAnalysis:
        running = self.session.scalars(select(GrowthAnalysis).where(
            GrowthAnalysis.state.in_([GrowthState.QUEUED, GrowthState.RUNNING]))).first()
        if running is not None:
            raise InvalidGrowth("já tem uma análise em andamento")
        analysis = GrowthAnalysis(instance=instance, state=GrowthState.QUEUED, model=parameters.model,
                                  effort=parameters.effort, goals=parameters.goals, parameters=parameters.numbers,
                                  preferences=preferences.strip())
        self.session.add(analysis)
        self.session.flush()
        EnqueueJob(self.session).execute(instance, None, PRECEDENTS_STEP, growth_analysis_id=analysis.id)
        return analysis
