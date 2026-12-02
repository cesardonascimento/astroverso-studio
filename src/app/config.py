import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

APP_DIR = Path(__file__).parent
CONTENT_DIR = APP_DIR.parent / "content"
WORK_DIR = Path("/data/work")
BACKUPS_DIR = Path("/data/backups")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    studio_password: str
    secret_key: str
    tz: str = "UTC"

    database_host: str
    database_port: int = 5432
    database_name: str
    database_user: str
    database_password: str

    s3_endpoint: str
    s3_bucket: str
    s3_access_key: str
    s3_secret_key: str

    whisper_model: str = "medium"
    whisper_device: str = "auto"
    whisper_compute_type: str = "auto"

    cutout_model: str = "auto"
    cutout_device: str = "auto"

    youtube_cookies_file: str = ""

    backup_dir: str = "./backups/db"

    @property
    def database_url(self) -> str:
        return (f"postgresql+psycopg://{self.database_user}:{self.database_password}"
                f"@{self.database_host}:{self.database_port}/{self.database_name}")


@lru_cache
def settings() -> Settings:
    return Settings()


def environment_values(names: list[str]) -> dict[str, str]:
    return {name: os.environ[name.upper()] for name in names if os.environ.get(name.upper())}
