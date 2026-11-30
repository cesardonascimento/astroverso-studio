from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import LlmCall


class MonthSpend:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, now: datetime) -> Decimal:
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        total = self.session.scalar(select(func.sum(LlmCall.cost_usd)).where(LlmCall.created_at >= month_start))
        return total or Decimal(0)
