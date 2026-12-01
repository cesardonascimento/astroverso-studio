from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps


class GrowthState:
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    DONE = "DONE"
    FAILED = "FAILED"


class GrowthAnalysis(Timestamps, Base):
    __tablename__ = "growth_analyses"

    id: Mapped[int] = mapped_column(primary_key=True)
    instance: Mapped[str] = mapped_column(String(64))
    state: Mapped[str] = mapped_column(String(16), default=GrowthState.QUEUED)
    model: Mapped[str] = mapped_column(String(64), default="")
    effort: Mapped[str] = mapped_column(String(16), default="")
    goals: Mapped[list] = mapped_column(JSONB, default=list)
    preferences: Mapped[str] = mapped_column(Text, default="")
    parameters: Mapped[dict] = mapped_column(JSONB, default=dict)
    context: Mapped[dict] = mapped_column(JSONB, default=dict)
    precedents: Mapped[list] = mapped_column(JSONB, default=list)
    paths: Mapped[list] = mapped_column(JSONB, default=list)
    summary: Mapped[str] = mapped_column(Text, default="")
    sources: Mapped[list] = mapped_column(JSONB, default=list)
    prompt_text: Mapped[str] = mapped_column(Text, default="")
    web_searches: Mapped[int] = mapped_column(default=0)
    web_fetches: Mapped[int] = mapped_column(default=0)
    cost_usd: Mapped[Decimal] = mapped_column(Numeric(10, 5), default=0)
    last_error: Mapped[str | None] = mapped_column(Text)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    chosen_goal: Mapped[str | None] = mapped_column(String(64))
    chosen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
