from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class MetricSource:
    MANUAL = "manual"


class AccountMetric(Base):
    __tablename__ = "account_metrics"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    followers: Mapped[int | None] = mapped_column(Integer)
    views_30d: Mapped[int | None] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(32), default=MetricSource.MANUAL)
    data: Mapped[dict] = mapped_column(JSONB, default=dict)

    account: Mapped["Account"] = relationship(back_populates="metrics")
