from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, Timestamps


class ThumbnailState:
    PREPARING = "PREPARING"
    READY = "READY"
    FAILED = "FAILED"


class Thumbnail(Timestamps, Base):
    __tablename__ = "thumbnails"

    id: Mapped[int] = mapped_column(primary_key=True)
    instance: Mapped[str] = mapped_column(String(64), index=True)
    account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id", ondelete="SET NULL"), index=True)
    generation_id: Mapped[int | None] = mapped_column(ForeignKey("generations.id", ondelete="SET NULL"), index=True)
    output_id: Mapped[int | None] = mapped_column(ForeignKey("outputs.id", ondelete="SET NULL"))
    algorithm: Mapped[str] = mapped_column(String(64))
    source: Mapped[dict] = mapped_column(JSONB, default=dict)
    title: Mapped[str] = mapped_column(Text, default="")
    instructions: Mapped[str] = mapped_column(Text, default="")
    look: Mapped[dict] = mapped_column(JSONB, default=dict)
    analysis: Mapped[dict] = mapped_column(JSONB, default=dict)
    history: Mapped[list] = mapped_column(JSONB, default=list)
    state: Mapped[str] = mapped_column(String(32), default=ThumbnailState.PREPARING)
    current_step: Mapped[str | None] = mapped_column(String(64))
    current_version: Mapped[int] = mapped_column(default=0)
    last_error: Mapped[str | None] = mapped_column(Text)
    cost_usd: Mapped[Decimal] = mapped_column(Numeric(10, 5), default=0)

    account: Mapped["Account | None"] = relationship()
    versions: Mapped[list["ThumbnailVersion"]] = relationship(back_populates="thumbnail",
                                                              order_by="ThumbnailVersion.version")

    @property
    def version(self) -> "ThumbnailVersion | None":
        return next((item for item in self.versions if item.version == self.current_version), None)
