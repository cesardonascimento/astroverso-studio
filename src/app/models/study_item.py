from datetime import datetime

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class StudyItem(Base):
    __tablename__ = "study_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    study_id: Mapped[int] = mapped_column(ForeignKey("studies.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(default=0)
    subject: Mapped[str] = mapped_column(String(120), index=True)
    label: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(120), default="")
    monetization_level: Mapped[str] = mapped_column(String(16))
    monetization_score: Mapped[int]
    hype_level: Mapped[str | None] = mapped_column(String(16))
    hype_score: Mapped[int | None]
    rationale: Mapped[str] = mapped_column(Text, default="")
    details: Mapped[dict] = mapped_column(JSONB, default=dict)
    sources: Mapped[list] = mapped_column(JSONB, default=list)
    measured_in_study_id: Mapped[int | None] = mapped_column(ForeignKey("studies.id", ondelete="SET NULL"))
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), index=True)

    study: Mapped["Study"] = relationship(back_populates="items", foreign_keys=[study_id])
    measured_in: Mapped["Study | None"] = relationship(foreign_keys=[measured_in_study_id])
    category_ref: Mapped["Category | None"] = relationship()

    @property
    def updated_at(self) -> datetime | None:
        return self.measured_in.finished_at if self.measured_in else self.study.finished_at
