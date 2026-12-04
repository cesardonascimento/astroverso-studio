from dataclasses import dataclass

import pynvml

MEGABYTE = 1024 * 1024


@dataclass(frozen=True)
class GpuInfo:
    name: str
    total_mb: int
    free_mb: int
    capability: tuple[int, int] | None = None


class DetectGpu:
    def execute(self) -> GpuInfo | None:
        try:
            pynvml.nvmlInit()
        except pynvml.NVMLError:
            return None
        try:
            if pynvml.nvmlDeviceGetCount() == 0:
                return None
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            memory = pynvml.nvmlDeviceGetMemoryInfo(handle)
            name = pynvml.nvmlDeviceGetName(handle)
            return GpuInfo(name=name.decode() if isinstance(name, bytes) else name,
                           total_mb=memory.total // MEGABYTE, free_mb=memory.free // MEGABYTE,
                           capability=self._capability(handle))
        except pynvml.NVMLError:
            return None
        finally:
            pynvml.nvmlShutdown()

    def _capability(self, handle) -> tuple[int, int] | None:
        try:
            major, minor = pynvml.nvmlDeviceGetCudaComputeCapability(handle)
        except pynvml.NVMLError:
            return None
        return int(major), int(minor)
