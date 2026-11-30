from datetime import UTC, datetime
from decimal import Decimal

from app.models import LlmCall
from app.services.costs import MonthSpend


def call(cost: str, created_at: datetime) -> LlmCall:
    return LlmCall(step="s", model="claude-sonnet-5-5", ok=True, cost_usd=Decimal(cost), created_at=created_at)


def test_month_spend_counts_only_the_current_month(session):
    session.add_all([call("1.25", datetime(2026, 11, 2, tzinfo=UTC)), call("0.50", datetime(2026, 11, 30, tzinfo=UTC)),
                     call("9.00", datetime(2026, 10, 31, 23, tzinfo=UTC))])
    session.commit()
    assert MonthSpend(session).execute(datetime(2026, 11, 30, 12, tzinfo=UTC)) == Decimal("1.75")
    assert MonthSpend(session).execute(datetime(2026, 12, 1, tzinfo=UTC)) == Decimal(0)


def test_header_shows_the_claude_month_total(client, session):
    session.add(call("2.40", datetime.now(UTC)))
    session.commit()
    badge = client.get("/costs/month").text
    assert "US$ 2.40" in badge and "Gasto com o Claude em" in badge
    assert 'hx-get="/costs/month"' in client.get("/generations").text
