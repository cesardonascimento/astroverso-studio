import gc
import threading
from typing import Any, Callable


class KeepModel:
    def __init__(self, load: Callable[[tuple], Any], idle_seconds: float):
        self._load = load
        self._idle_seconds = idle_seconds
        self._lock = threading.Lock()
        self._model = None
        self._key = None
        self._timer: threading.Timer | None = None

    def execute(self, key: tuple, work: Callable[[Any], Any]) -> Any:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
            if self._model is None or self._key != key:
                self._model = None
                gc.collect()
                self._model = self._load(key)
                self._key = key
            try:
                return work(self._model)
            finally:
                self._timer = threading.Timer(self._idle_seconds, self._release)
                self._timer.daemon = True
                self._timer.start()

    def _release(self) -> None:
        with self._lock:
            if threading.current_thread() is not self._timer:
                return
            self._model = None
            self._key = None
            gc.collect()
