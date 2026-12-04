from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import LlmCall
from app.services.costs.paid_services import PAID_SERVICES, PaidService, service_of

VOICE_TEST_STEP = "voice_test"
AREAS = (("thumbnail_id", "Thumbs"), ("study_id", "Estudos"), ("growth_analysis_id", "Crescimento"),
         ("account_plan_id", "Planos das contas"), ("generation_id", "Gerações"), ("media_item_id", "Acervo"))


@dataclass
class ExpenseLine:
    label: str
    cost: Decimal = Decimal(0)
    calls: int = 0
    share: float = 0.0
    service: PaidService | None = None


@dataclass
class ExpenseSummary:
    total: Decimal
    previous_total: Decimal
    services: list[ExpenseLine] = field(default_factory=list)
    areas: list[ExpenseLine] = field(default_factory=list)


def month_start(moment: datetime) -> datetime:
    return moment.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


class MonthExpenses:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, now: datetime) -> ExpenseSummary:
        start = month_start(now)
        previous_start = month_start(start - timedelta(days=1))
        previous = self.session.scalar(select(func.sum(LlmCall.cost_usd))
                                       .where(LlmCall.created_at >= previous_start, LlmCall.created_at < start))
        area = case(*[(getattr(LlmCall, column).is_not(None), label) for column, label in AREAS],
                    (LlmCall.step == VOICE_TEST_STEP, "Teste de voz"), else_="Outros")
        rows = self.session.execute(select(LlmCall.model, area, func.sum(LlmCall.cost_usd), func.count())
                                    .where(LlmCall.created_at >= start).group_by(LlmCall.model, area)).all()
        services = {service.key: ExpenseLine(service.label, service=service) for service in PAID_SERVICES}
        areas: dict[str, ExpenseLine] = {}
        for model, area_label, cost, calls in rows:
            service = service_of(model or "")
            line = services.setdefault(service.key, ExpenseLine(service.label, service=service))
            line.cost += cost or Decimal(0)
            line.calls += calls
            spot = areas.setdefault(area_label, ExpenseLine(area_label))
            spot.cost += cost or Decimal(0)
            spot.calls += calls
        total = sum((line.cost for line in services.values()), Decimal(0))
        for line in [*services.values(), *areas.values()]:
            line.share = float(line.cost / total) if total else 0.0
        return ExpenseSummary(total, previous or Decimal(0), list(services.values()),
                              sorted(areas.values(), key=lambda line: line.cost, reverse=True))

