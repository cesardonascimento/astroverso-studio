import gc
import sys
import threading
from dataclasses import dataclass, field
from typing import Any, Callable


OUT_OF_MEMORY = ("out of memory", "failed to allocate memory", "cudaerrormemoryallocation", "cuda_error_out_of_memory")


def empty_cuda_cache() -> None:
    torch = sys.modules.get("torch")
    if torch is not None and torch.cuda.is_available():
        torch.cuda.empty_cache()


class GpuBusy(RuntimeError):
    pass


def is_out_of_memory(error: Exception) -> bool:
    text = str(error).lower()
    return any(sign in text for sign in OUT_OF_MEMORY)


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
        empty_cuda_cache()


class KeepModel:
    def __init__(self, slot: ModelSlot, load: Callable[[tuple], Any], idle_seconds: float,
                 ensure_room: Callable[[tuple], None] | None = None):
        self.slot = slot
        self._load = load
        self._idle_seconds = idle_seconds
        self._ensure_room = ensure_room

    def execute(self, key: tuple, work: Callable[[Any], Any]) -> Any:
        slot = self.slot
        with slot.lock:
            if slot.timer is not None:
                slot.timer.cancel()
            try:
                if slot.model is None or slot.key != key:
                    slot.empty()
                    if self._ensure_room:
                        self._ensure_room(key)
                    slot.model = self._load(key)
                    slot.key = key
                return work(slot.model)
            except Exception as error:
                if not is_out_of_memory(error):
                    raise
                slot.empty()
                raise GpuBusy(f"a GPU ficou sem memória ({str(error)[:200]})") from error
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
