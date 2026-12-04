from dataclasses import dataclass

MODELS = {
    "large": ("florence-community/Florence-2-large", "facebook/sam2.1-hiera-large"),
    "base": ("florence-community/Florence-2-base", "facebook/sam2.1-hiera-small"),
}
GPU_NEEDED_MB = {"large": 4000, "base": 2000}
BFLOAT16_CAPABILITY = (8, 0)


@dataclass(frozen=True)
class SegmentChoice:
    model: str
    device: str
    precision: str
    reason: str
    needed_mb: int = 0

    @property
    def detector(self) -> str:
        return MODELS[self.model][0]

    @property
    def segmenter(self) -> str:
        return MODELS[self.model][1]


class ResolveSegmentModel:
    def execute(self, device: str, vram_mb: int | None, capability: tuple[int, int] | None) -> SegmentChoice:
        wants_gpu = device == "cuda" or (device == "auto" and vram_mb is not None)
        if wants_gpu:
            precision = "bfloat16" if capability and capability >= BFLOAT16_CAPABILITY else "float16"
            size = next((name for name, needed in GPU_NEEDED_MB.items() if vram_mb is None or vram_mb >= needed),
                        None)
            if size:
                return SegmentChoice(size, "cuda", precision, f"{vram_mb} MB de VRAM na placa", GPU_NEEDED_MB[size])
            if device == "cuda":
                return SegmentChoice("base", "cuda", precision, f"GPU pedida no .env, a placa tem só {vram_mb} MB",
                                     GPU_NEEDED_MB["base"])
        reason = "CPU pedida no .env" if device == "cpu" else (
            "sem GPU NVIDIA" if vram_mb is None else f"a placa tem só {vram_mb} MB de VRAM")
        return SegmentChoice("base", "cpu", "float32", reason)
