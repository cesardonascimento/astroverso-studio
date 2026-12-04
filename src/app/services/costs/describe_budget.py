from dataclasses import dataclass
from decimal import Decimal

WARNING_RATIO = Decimal("0.8")


@dataclass(frozen=True)
class BudgetStatus:
    spent: Decimal
    budget: Decimal
    level: str


class DescribeBudget:
    def execute(self, spent: Decimal, budget_usd: float) -> BudgetStatus:
        budget = Decimal(str(budget_usd))
        if budget <= 0:
            return BudgetStatus(spent, budget, "none")
        if spent >= budget:
            return BudgetStatus(spent, budget, "paused")
        if spent >= budget * WARNING_RATIO:
            return BudgetStatus(spent, budget, "warning")
        return BudgetStatus(spent, budget, "ok")
