from PIL import Image

from imagegen_service.keep_model import KeepModel
from imagegen_service.resolve_model import GENERATE_REPO, GENERATE_STEPS, ImagegenChoice

MAX_SIDE = 1536
STEP = 16


def load_generator(key: tuple):
    import torch
    from diffusers.pipelines.z_image.pipeline_z_image import ZImagePipeline
    from nunchaku import NunchakuZImageTransformer2DModel
    _, model = key
    transformer = NunchakuZImageTransformer2DModel.from_pretrained(model, torch_dtype=torch.bfloat16)
    pipeline = ZImagePipeline.from_pretrained(GENERATE_REPO, transformer=transformer, torch_dtype=torch.bfloat16,
                                              low_cpu_mem_usage=False)
    pipeline.enable_model_cpu_offload()
    return pipeline


def fit_size(width: int, height: int) -> tuple[int, int]:
    scale = min(1.0, MAX_SIDE / max(width, height))
    return (max(round(width * scale / STEP) * STEP, STEP), max(round(height * scale / STEP) * STEP, STEP))


def run_generate(pipeline, prompt: str, width: int, height: int, seed: int) -> Image.Image:
    import torch
    width, height = fit_size(width, height)
    return pipeline(prompt=prompt, width=width, height=height, num_inference_steps=GENERATE_STEPS, guidance_scale=0.0,
                    generator=torch.Generator().manual_seed(seed)).images[0]


class GenerateImage:
    def __init__(self, keeper: KeepModel):
        self.keeper = keeper

    def execute(self, prompt: str, width: int, height: int, seed: int, choice: ImagegenChoice) -> Image.Image:
        key = ("generate", choice.generate_model)
        return self.keeper.execute(key, lambda pipeline: run_generate(pipeline, prompt, width, height, seed))
