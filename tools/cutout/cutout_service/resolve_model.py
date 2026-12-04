from dataclasses import dataclass

GPU_MODELS = (("birefnet-portrait", 6000), ("birefnet-general-lite", 2500))
CPU_MODELS = (("birefnet-portrait", 10000), ("isnet-general-use", 3000))
SMALLEST_MODEL = "u2net_human_seg"


@dataclass(frozen=True)
class CutoutChoice:
    model: str
    device: str
    reason: str
    needed_mb: int = 0


class ResolveCutoutModel:
    def execute(self, model: str, device: str, vram_mb: int | None, free_ram_mb: int | None) -> CutoutChoice:
        wants_gpu = device == "cuda" or (device == "auto" and vram_mb is not None)
        if model != "auto":
            needed = dict(GPU_MODELS).get(model, GPU_MODELS[-1][1]) if wants_gpu else 0
            return CutoutChoice(model, "cuda" if wants_gpu else "cpu", "modelo fixo no .env", needed)
        if wants_gpu:
            fitting = self._fitting(GPU_MODELS, vram_mb)
            if fitting:
                return CutoutChoice(fitting, "cuda", f"{vram_mb} MB de VRAM na placa", dict(GPU_MODELS)[fitting])
            if device == "cuda":
                return CutoutChoice(GPU_MODELS[-1][0], "cuda", f"GPU pedida no .env, a placa tem só {vram_mb} MB",
                                    GPU_MODELS[-1][1])
        reason = "sem GPU NVIDIA" if vram_mb is None else f"a placa tem só {vram_mb} MB de VRAM"
        if device == "cpu":
            reason = "CPU pedida no .env"
        return CutoutChoice(self._fitting(CPU_MODELS, free_ram_mb) or SMALLEST_MODEL, "cpu",
                            f"{reason}; {free_ram_mb if free_ram_mb is not None else '?'} MB de RAM livres")

    def _fitting(self, models: tuple[tuple[str, int], ...], free_mb: int | None) -> str | None:
        if free_mb is None:
            return models[0][0] if models is CPU_MODELS else None
        return next((name for name, needed in models if free_mb >= needed), None)
