import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class ServiceConfig:
    device: str
    idle_seconds: int


@lru_cache
def service_config() -> ServiceConfig:
    return ServiceConfig(device=os.environ.get("SEGMENT_DEVICE", "auto"),
                         idle_seconds=int(os.environ.get("SEGMENT_IDLE_SECONDS", "600")))
