from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, Timestamps


class StudyState:
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    DONE = "DONE"
    FAILED = "FAILED"


class StudyView:
    NETWORKS = "networks"
    COUNTRIES = "countries"
    TOPICS = "topics"


class Study(Timestamps, Base):
    __tablename__ = "studies"

    id: Mapped[int] = mapped_column(primary_key=True)
    view: Mapped[str] = mapped_column(String(32), index=True)
    country: Mapped[str | None] = mapped_column(String(2))
    instance: Mapped[str] = mapped_column(String(64))
    state: Mapped[str] = mapped_column(String(16), default=StudyState.QUEUED)
    subjects: Mapped[list] = mapped_column(JSONB, default=list)
    model: Mapped[str] = mapped_column(String(64), default="")
    effort: Mapped[str] = mapped_column(String(16), default="")
    max_web_searches: Mapped[int] = mapped_column(default=0)
    parameters: Mapped[dict] = mapped_column(JSONB, default=dict)
    prompt_text: Mapped[str] = mapped_column(Text, default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    sources: Mapped[list] = mapped_column(JSONB, default=list)
    signals: Mapped[dict] = mapped_column(JSONB, default=dict)
    web_searches: Mapped[int] = mapped_column(default=0)
    web_fetches: Mapped[int] = mapped_column(default=0)
    cost_usd: Mapped[Decimal] = mapped_column(Numeric(10, 5), default=0)
    last_error: Mapped[str | None] = mapped_column(Text)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    items: Mapped[list["StudyItem"]] = relationship(back_populates="study", order_by="StudyItem.position",
                                                    cascade="all, delete-orphan",
                                                    foreign_keys="StudyItem.study_id")
