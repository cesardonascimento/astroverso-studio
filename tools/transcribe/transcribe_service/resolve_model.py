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


class ResolveWhisperModel:
    def execute(self, model: str, compute_type: str, gpu: GpuInfo | None) -> WhisperChoice:
        if gpu is None:
            raise NoUsableGpu("nenhuma GPU NVIDIA visível no container")
        if gpu.capability is not None and gpu.capability < HALF_PRECISION_CAPABILITY:
            raise NoUsableGpu("GPU sem float16 (compute capability abaixo de 7.0)")
        fitting = [plan for plan in GPU_PLANS if gpu.free_mb >= plan[2]]
        if model != "auto":
            precision = next((plan[1] for plan in fitting if plan[0] == model), "int8_float16")
            return WhisperChoice(model, self._precision(precision, compute_type), "modelo fixo no .env")
        if not fitting:
            raise NoUsableGpu(f"só {gpu.free_mb} MB de VRAM livres; o menor modelo pede {GPU_PLANS[-1][2]} MB")
        name, precision, _ = fitting[0]
        return WhisperChoice(name, self._precision(precision, compute_type), f"{gpu.free_mb} MB de VRAM livres")

    def _precision(self, planned: str, compute_type: str) -> str:
        return planned if compute_type == "auto" else compute_type
