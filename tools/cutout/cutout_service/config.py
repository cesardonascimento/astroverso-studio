import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class ServiceConfig:
    model: str
    device: str
    idle_seconds: int


@lru_cache
def service_config() -> ServiceConfig:
    return ServiceConfig(model=os.environ.get("CUTOUT_MODEL", "auto"),
                         device=os.environ.get("CUTOUT_DEVICE", "auto"),
                         idle_seconds=int(os.environ.get("CUTOUT_IDLE_SECONDS", "600")))
