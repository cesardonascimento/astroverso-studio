import gc
import threading
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class ModelSlot:
    lock: threading.Lock = field(default_factory=threading.Lock)
    model: Any = None
    key: tuple | None = None
    timer: threading.Timer | None = None

    def empty(self) -> None:
        if self.timer is not None:
            self.timer.cancel()
        self.timer = None
        self.model = None
        self.key = None
        gc.collect()


class KeepModel:
    def __init__(self, slot: ModelSlot, load: Callable[[tuple], Any], idle_seconds: float):
        self.slot = slot
        self._load = load
        self._idle_seconds = idle_seconds

    def execute(self, key: tuple, work: Callable[[Any], Any]) -> Any:
        slot = self.slot
        with slot.lock:
            if slot.timer is not None:
                slot.timer.cancel()
            if slot.model is None or slot.key != key:
                slot.empty()
                slot.model = self._load(key)
                slot.key = key
            try:
                return work(slot.model)
            finally:
                slot.timer = threading.Timer(self._idle_seconds, self._release_when_idle)
                slot.timer.daemon = True
                slot.timer.start()

    def _release_when_idle(self) -> None:
        with self.slot.lock:
            if threading.current_thread() is self.slot.timer:
                self.slot.empty()


class FreeModel:
    def __init__(self, slot: ModelSlot):
        self.slot = slot

    def execute(self) -> bool:
        with self.slot.lock:
            loaded = self.slot.model is not None
            self.slot.empty()
        return loaded
