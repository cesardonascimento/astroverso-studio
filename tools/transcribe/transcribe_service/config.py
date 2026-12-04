import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class ServiceConfig:
    model: str
    compute_type: str
    idle_seconds: int


@lru_cache
def service_config() -> ServiceConfig:
    return ServiceConfig(model=os.environ.get("WHISPER_MODEL", "auto"),
                         compute_type=os.environ.get("WHISPER_COMPUTE_TYPE", "auto"),
                         idle_seconds=int(os.environ.get("WHISPER_IDLE_SECONDS", "600")))
