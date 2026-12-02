from dataclasses import dataclass

GPU_PLANS = (("large-v3", "float16", 5500), ("large-v3", "int8_float16", 3500), ("medium", "int8_float16", 2000))
CPU_PLANS = (("medium", "int8", 4000, 8), ("small", "int8", 0, 0))
HALF_PRECISION_CAPABILITY = (7, 0)


@dataclass(frozen=True)
class WhisperHardware:
    free_vram_mb: int | None
    capability: tuple[int, int] | None
    free_ram_mb: int | None
    cores: int


@dataclass(frozen=True)
class WhisperChoice:
    model: str
    device: str
    compute_type: str
    reason: str


class ResolveWhisperModel:
    def execute(self, model: str, device: str, compute_type: str, hardware: WhisperHardware) -> WhisperChoice:
        self.compute_type = compute_type
        if device == "cpu":
            return self._on_cpu(model, hardware, "CPU pedida no .env")
        if device == "cuda":
            return self._on_gpu(model, hardware, forced=True)
        if hardware.free_vram_mb is None:
            return self._on_cpu(model, hardware, "sem GPU NVIDIA")
        if hardware.capability is None or hardware.capability < HALF_PRECISION_CAPABILITY:
            return self._on_cpu(model, hardware, "GPU sem float16 (compute capability abaixo de 7.0)")
        return self._on_gpu(model, hardware, forced=False)

    def _on_gpu(self, model: str, hardware: WhisperHardware, forced: bool) -> WhisperChoice:
        free = hardware.free_vram_mb
        fitting = [plan for plan in GPU_PLANS if free is None or free >= plan[2]]
        if model != "auto":
            precision = next((plan[1] for plan in fitting if plan[0] == model), "int8_float16")
            return WhisperChoice(model, "cuda", self._precision(precision), "modelo fixo no .env")
        if fitting:
            name, precision, _ = fitting[0]
            reason = f"{free} MB de VRAM livres" if free is not None else "GPU pedida no .env"
            return WhisperChoice(name, "cuda", self._precision(precision), reason)
        if forced:
            name, precision, _ = GPU_PLANS[-1]
            return WhisperChoice(name, "cuda", self._precision(precision), f"GPU pedida no .env, só {free} MB livres")
        return self._on_cpu(model, hardware, f"só {free} MB de VRAM livres")

    def _on_cpu(self, model: str, hardware: WhisperHardware, reason: str) -> WhisperChoice:
        if model != "auto":
            return WhisperChoice(model, "cpu", self._precision("int8"), f"modelo fixo no .env; {reason}")
        ram = hardware.free_ram_mb or 0
        name, precision = next((plan[0], plan[1]) for plan in CPU_PLANS
                               if ram >= plan[2] and hardware.cores >= plan[3])
        return WhisperChoice(name, "cpu", self._precision(precision),
                             f"{reason}; {hardware.free_ram_mb or '?'} MB de RAM livres, {hardware.cores} núcleos")

    def _precision(self, planned: str) -> str:
        return planned if self.compute_type == "auto" else self.compute_type
