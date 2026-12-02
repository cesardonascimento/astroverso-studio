from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class ThumbnailVersion(Base):
    __tablename__ = "thumbnail_versions"
    __table_args__ = (UniqueConstraint("thumbnail_id", "version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    thumbnail_id: Mapped[int] = mapped_column(ForeignKey("thumbnails.id", ondelete="CASCADE"), index=True)
    version: Mapped[int]
    kind: Mapped[str] = mapped_column(String(16))
    request: Mapped[str | None] = mapped_column(Text)
    variants: Mapped[list] = mapped_column(JSONB, default=list)
    chosen: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    thumbnail: Mapped["Thumbnail"] = relationship(back_populates="versions")
