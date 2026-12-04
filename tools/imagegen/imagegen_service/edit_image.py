import math

from PIL import Image

from imagegen_service.keep_model import KeepModel
from imagegen_service.resolve_model import EDIT_REPO, EDIT_STEPS, ImagegenChoice

SCHEDULER = {"base_image_seq_len": 256, "base_shift": math.log(3), "invert_sigmas": False,
             "max_image_seq_len": 8192, "max_shift": math.log(3), "num_train_timesteps": 1000, "shift": 1.0,
             "shift_terminal": None, "stochastic_sampling": False, "time_shift_type": "exponential",
             "use_beta_sigmas": False, "use_dynamic_shifting": True, "use_exponential_sigmas": False,
             "use_karras_sigmas": False}
BLOCKS_ON_GPU = {"sequential": 1, "model": 20}


def load_editor(key: tuple):
    import torch
    from diffusers import FlowMatchEulerDiscreteScheduler, QwenImageEditPlusPipeline
    from nunchaku import NunchakuQwenImageTransformer2DModel
    _, model, offload = key
    transformer = NunchakuQwenImageTransformer2DModel.from_pretrained(model)
    pipeline = QwenImageEditPlusPipeline.from_pretrained(
        EDIT_REPO, transformer=transformer, scheduler=FlowMatchEulerDiscreteScheduler.from_config(SCHEDULER),
        torch_dtype=torch.bfloat16)
    transformer.set_offload(True, use_pin_memory=False, num_blocks_on_gpu=BLOCKS_ON_GPU[offload])
    pipeline._exclude_from_cpu_offload.append("transformer")
    if offload == "model":
        pipeline.enable_model_cpu_offload()
    else:
        pipeline.enable_sequential_cpu_offload()
    return pipeline


def run_edit(pipeline, images: list[Image.Image], prompt: str, seed: int) -> Image.Image:
    import torch
    generator = torch.Generator("cpu").manual_seed(seed)
    result = pipeline(image=[image.convert("RGB") for image in images], prompt=prompt, true_cfg_scale=1.0,
                      num_inference_steps=EDIT_STEPS, generator=generator).images[0]
    return result.resize(images[0].size, Image.Resampling.LANCZOS)


class EditImage:
    def __init__(self, keeper: KeepModel):
        self.keeper = keeper

    def execute(self, images: list[Image.Image], prompt: str, choice: ImagegenChoice, seed: int = 0) -> Image.Image:
        key = ("edit", choice.edit_model, choice.offload)
        return self.keeper.execute(key, lambda pipeline: run_edit(pipeline, images, prompt, seed))
