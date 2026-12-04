from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Generation, GenerationState, Output, Thumbnail, ThumbnailState

HISTORY = timedelta(days=60)


@dataclass(frozen=True)
class CostAverages:
    per_output: Decimal | None
    per_thumbnail: Decimal | None


class EstimateCost:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> CostAverages:
        since = datetime.now(UTC) - HISTORY
        outputs = (select(Output.generation_id, func.count().label("count")).group_by(Output.generation_id)
                   .subquery())
        per_output = self.session.scalar(
            select(func.avg(Generation.cost_usd / outputs.c.count))
            .join(outputs, outputs.c.generation_id == Generation.id)
            .where(Generation.state == GenerationState.READY, Generation.created_at >= since,
                   Generation.cost_usd > 0))
        per_thumbnail = self.session.scalar(
            select(func.avg(Thumbnail.cost_usd))
            .where(Thumbnail.state == ThumbnailState.READY, Thumbnail.created_at >= since, Thumbnail.cost_usd > 0))
        return CostAverages(per_output, per_thumbnail)
