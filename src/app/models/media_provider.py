from sqlalchemy import String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps


class MediaProvider(Timestamps, Base):
    __tablename__ = "media_providers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    active: Mapped[bool] = mapped_column(default=True)
    api_key: Mapped[str] = mapped_column(Text, default="")
    auth_in: Mapped[str] = mapped_column(String(10), default="header")
    auth_name: Mapped[str] = mapped_column(String(100), default="Authorization")
    auth_format: Mapped[str] = mapped_column(String(200), default="{key}")
    kinds: Mapped[dict] = mapped_column(JSONB, default=dict)
