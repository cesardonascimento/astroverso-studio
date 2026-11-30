from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, Timestamps


class PlanState:
    DRAFTING = "DRAFTING"
    ACTIVE = "ACTIVE"
    SUPERSEDED = "SUPERSEDED"
    FAILED = "FAILED"


class PlanOrigin:
    PATH = "path"
    REVISION = "revision"
    MANUAL = "manual"


class AccountPlan(Timestamps, Base):
    __tablename__ = "account_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(default=1)
    origin: Mapped[str] = mapped_column(String(16))
    state: Mapped[str] = mapped_column(String(16), default=PlanState.DRAFTING)
    instance: Mapped[str] = mapped_column(String(64))
    growth_analysis_id: Mapped[int | None] = mapped_column(ForeignKey("growth_analyses.id", ondelete="SET NULL"))
    goal: Mapped[str] = mapped_column(String(64), default="")
    country: Mapped[str] = mapped_column(String(2))
    niche_key: Mapped[str] = mapped_column(String(80))
    niche_name: Mapped[str] = mapped_column(String(120))
    audience: Mapped[str] = mapped_column(Text, default="")
    editorial_line: Mapped[str] = mapped_column(Text, default="")
    role: Mapped[str] = mapped_column(Text, default="")
    videos_per_week: Mapped[int] = mapped_column(default=1)
    strategies: Mapped[list] = mapped_column(JSONB, default=list)
    phases: Mapped[list] = mapped_column(JSONB, default=list)
    current_phase: Mapped[int] = mapped_column(default=0)
    phase_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    summary: Mapped[str] = mapped_column(Text, default="")
    request: Mapped[str] = mapped_column(Text, default="")
    sources: Mapped[list] = mapped_column(JSONB, default=list)
    prompt_text: Mapped[str] = mapped_column(Text, default="")
    model: Mapped[str] = mapped_column(String(64), default="")
    effort: Mapped[str] = mapped_column(String(16), default="")
    parameters: Mapped[dict] = mapped_column(JSONB, default=dict)
    web_searches: Mapped[int] = mapped_column(default=0)
    web_fetches: Mapped[int] = mapped_column(default=0)
    cost_usd: Mapped[Decimal] = mapped_column(Numeric(10, 5), default=0)
    last_error: Mapped[str | None] = mapped_column(Text)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    account: Mapped["Account"] = relationship(back_populates="plans")
