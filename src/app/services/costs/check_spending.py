from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.ai.claude import SpendingPaused
from app.config import settings
from app.services.costs.month_spend import MonthSpend


class CheckSpending:
    def __init__(self, session: Session, budget_usd: float):
        self.session = session
        self.budget_usd = budget_usd

    def execute(self) -> None:
        if self.budget_usd <= 0:
            return
        spent = MonthSpend(self.session).execute(datetime.now(ZoneInfo(settings().tz)))
        if spent >= Decimal(str(self.budget_usd)):
            raise SpendingPaused(f"teto mensal atingido: US$ {spent:.2f} de US$ {self.budget_usd:.2f}. As chamadas "
                                 "pagas esperam até subir o teto nas Configurações ou virar o mês.")
