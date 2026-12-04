from dataclasses import dataclass

MIN_VRAM_MB = 11000
EDIT_NEEDED_MB = 10000
UPSCALE_NEEDED_MB = 1500
GENERATE_NEEDED_MB = 9000
GENERATE_REPO = "Tongyi-MAI/Z-Image-Turbo"
GENERATE_STEPS = 8
GENERATE_RANK = 128
WHOLE_PIPELINE_VRAM_MB = 24000
FP4_CAPABILITY = (12, 0)
EDIT_REPO = "Qwen/Qwen-Image-Edit-2509"
EDIT_STEPS = 8
EDIT_RANK = 128
UPSCALER_URL = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth"


@dataclass(frozen=True)
class ImagegenChoice:
    ready: bool
    reason: str
    precision: str = ""
    offload: str = ""

    @property
    def edit_model(self) -> str:
        return (f"nunchaku-tech/nunchaku-qwen-image-edit-2509/lightning-251115/svdq-{self.precision}_r{EDIT_RANK}"
                f"-qwen-image-edit-2509-lightning-{EDIT_STEPS}steps-251115.safetensors")


    @property
    def generate_model(self) -> str:
        return f"nunchaku-tech/nunchaku-z-image-turbo/svdq-{self.precision}_r{GENERATE_RANK}-z-image-turbo.safetensors"


class ResolveImagegenModel:
    def execute(self, vram_mb: int | None, capability: tuple[int, int] | None) -> ImagegenChoice:
        if vram_mb is None:
            return ImagegenChoice(False, "sem GPU NVIDIA: a geração e a edição de imagem ficam desligadas")
        if vram_mb < MIN_VRAM_MB:
            return ImagegenChoice(False, f"a placa tem {vram_mb} MB de VRAM; a edição pede {MIN_VRAM_MB} MB")
        precision = "fp4" if capability and capability >= FP4_CAPABILITY else "int4"
        offload = "model" if vram_mb >= WHOLE_PIPELINE_VRAM_MB else "sequential"
        return ImagegenChoice(True, f"{vram_mb} MB de VRAM na placa", precision, offload)
