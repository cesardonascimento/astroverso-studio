import time

from pydantic import BaseModel, Field

from app.config import settings
from app.lib.database import open_session

CACHE_SECONDS = 30


class StudioSettings(BaseModel):
    anthropic_api_key: str = ""
    youtube_api_key: str = ""
    elevenlabs_api_key: str = ""
    elevenlabs_voice_id: str = ""
    gemini_api_key: str = ""
    webdav_url: str = ""
    webdav_user: str = ""
    webdav_password: str = ""
    webdav_mirror_dir: str = "Astroverso Studio"
    cut_model: str = "claude-sonnet-5-5"
    thumbnail_model: str = "claude-sonnet-5-5"
    study_model: str = "claude-sonnet-5-5"
    study_effort: str = "medium"
    study_web_searches: int = Field(8, ge=0, le=50)
    growth_model: str = "claude-opus-5-5"
    growth_effort: str = "high"
    growth_web_searches: int = Field(12, ge=0, le=50)
    content_language: str = "pt-BR"
    creator_country: str = "BR"
    acervo_dir: str = "Acervo"
    acervo_model: str = "claude-haiku-5-5"
    research_batch: str = "studies"
    render_encoder: str = "h264_nvenc"
    creation_window: str = "on"
    thumbnail_judge: str = "on"
    thumbnail_harmonize: str = "on"
    thumbnail_generate: str = "on"
    image_api: str = "off"
    image_api_model: str = "gemini-nano-banana-2.1"
    creation_window_start: int = Field(1, ge=0, le=23)
    creation_window_end: int = Field(7, ge=0, le=23)
    monthly_budget_usd: float = Field(30, ge=0, le=100000)


_cache: dict[str, tuple[float, StudioSettings]] = {}


def studio_settings() -> StudioSettings:
    cached = _cache.get("current")
    if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
        return cached[1]
    current = _read()
    _cache["current"] = (time.monotonic(), current)
    return current


def forget_studio_settings() -> None:
    _cache.clear()


def _read() -> StudioSettings:
    from app.services.settings.load_studio_settings import LoadStudioSettings

    with open_session(settings().database_url) as session:
        return LoadStudioSettings(session).execute()
