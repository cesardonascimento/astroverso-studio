from dataclasses import dataclass

from transcribe_service.detect_gpu import GpuInfo

GPU_PLANS = (("large-v3", "float16", 5500), ("large-v3", "int8_float16", 3500), ("medium", "int8_float16", 2000))
HALF_PRECISION_CAPABILITY = (7, 0)


class NoUsableGpu(RuntimeError):
    pass


@dataclass(frozen=True)
class WhisperChoice:
    model: str
    compute_type: str
    reason: str
    needed_mb: int = 0


class ResolveWhisperModel:
    def execute(self, model: str, compute_type: str, gpu: GpuInfo | None) -> WhisperChoice:
        if gpu is None:
            raise NoUsableGpu("nenhuma GPU NVIDIA visível no container")
        if gpu.capability is not None and gpu.capability < HALF_PRECISION_CAPABILITY:
            raise NoUsableGpu("GPU sem float16 (compute capability abaixo de 7.0)")
        fitting = [plan for plan in GPU_PLANS if gpu.total_mb >= plan[2]]
        if model != "auto":
            precision, needed = next(((plan[1], plan[2]) for plan in fitting if plan[0] == model),
                                     ("int8_float16", GPU_PLANS[-1][2]))
            return WhisperChoice(model, self._precision(precision, compute_type), "modelo fixo no .env", needed)
        if not fitting:
            raise NoUsableGpu(f"a placa tem só {gpu.total_mb} MB de VRAM; o menor modelo pede {GPU_PLANS[-1][2]} MB")
        name, precision, needed = fitting[0]
        return WhisperChoice(name, self._precision(precision, compute_type), f"{gpu.total_mb} MB de VRAM na placa",
                             needed)

    def _precision(self, planned: str, compute_type: str) -> str:
        return planned if compute_type == "auto" else compute_type
