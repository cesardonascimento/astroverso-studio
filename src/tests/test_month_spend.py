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


def test_user_menu_shows_the_month_total_and_links_to_the_dashboard(client, session):
    session.add(call("2.40", datetime.now(UTC)))
    session.commit()
    badge = client.get("/costs/month").text
    assert "US$ 2.40" in badge and "Despesas com APIs pagas em" in badge and 'href="/#despesas"' in badge
    page = client.get("/generations").text
    assert 'hx-get="/costs/month"' in page and "Despesas do mês" in page


def test_month_expenses_split_by_service_and_area(session):
    from app.services.costs import MonthExpenses

    now = datetime(2026, 12, 4, 12, tzinfo=UTC)
    session.add_all([
        call("1.00", datetime(2026, 12, 2, tzinfo=UTC)),
        LlmCall(step="image_api", model="gemini-nano-banana-2.1", ok=True, cost_usd=Decimal("0.05"),
                created_at=datetime(2026, 12, 3, tzinfo=UTC)),
        LlmCall(step="voice_test", model="eleven_flash_v2_5", ok=True, cost_usd=Decimal("0.02"),
                created_at=datetime(2026, 12, 3, tzinfo=UTC)),
        call("3.00", datetime(2026, 11, 20, tzinfo=UTC)),
    ])
    session.commit()
    summary = MonthExpenses(session).execute(now)
    assert summary.total == Decimal("1.07") and summary.previous_total == Decimal("3.00")
    services = {line.service.key: (line.cost, line.calls) for line in summary.services}
    assert services == {"claude": (Decimal("1.00"), 1), "gemini": (Decimal("0.05"), 1),
                        "elevenlabs": (Decimal("0.02"), 1)}
    assert {line.label: line.cost for line in summary.areas} == {"Outros": Decimal("1.05"),
                                                                 "Teste de voz": Decimal("0.02")}


def test_every_paid_model_belongs_to_a_service():
    from app.ai.image_api import IMAGE_APIS
    from app.ai.tts.elevenlabs_voice import ELEVENLABS_MODEL
    from app.services.costs import OTHER_SERVICE, service_of
    from app.services.settings.catalog import MODEL_CHOICES

    models = [choice.value for choice in MODEL_CHOICES] + [ELEVENLABS_MODEL]
    models += [model for option in IMAGE_APIS.values() for model in option.models]
    assert [model for model in models if service_of(model) is OTHER_SERVICE] == []


def test_dashboard_shows_the_expenses_card(client, session):
    session.add(call("2.40", datetime.now(UTC)))
    session.commit()
    assert 'hx-get="/costs/summary"' in client.get("/").text
    card = client.get("/costs/summary").text
    assert "Despesas de" in card and "Claude (Anthropic)" in card and "Google Gemini" in card and "US$ 2.40" in card
