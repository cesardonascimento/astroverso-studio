from PIL import Image

from imagegen_service.keep_model import KeepModel
from imagegen_service.resolve_model import UPSCALER_URL

TILE = 512


def load_upscaler(key: tuple):
    import torch
    from spandrel import ModelLoader
    state = torch.hub.load_state_dict_from_url(UPSCALER_URL, map_location="cpu", progress=False)
    return ModelLoader().load_from_state_dict(state).cuda().eval()


def run_upscale(model, image: Image.Image) -> Image.Image:
    import numpy
    import torch
    rgb = image.convert("RGB")
    tensor = torch.from_numpy(numpy.asarray(rgb)).permute(2, 0, 1).float().div(255).unsqueeze(0).cuda()
    with torch.inference_mode():
        output = model(tensor).clamp(0, 1)
    pixels = output.squeeze(0).permute(1, 2, 0).mul(255).round().byte().cpu().numpy()
    result = Image.fromarray(pixels)
    if image.mode == "RGBA":
        result.putalpha(image.getchannel("A").resize(result.size, Image.Resampling.LANCZOS))
    return result


class UpscaleImage:
    def __init__(self, keeper: KeepModel):
        self.keeper = keeper

    def execute(self, image: Image.Image) -> Image.Image:
        if image.width * image.height > TILE * TILE * 4:
            image = image.copy()
            image.thumbnail((TILE * 2, TILE * 2), Image.Resampling.LANCZOS)
        return self.keeper.execute(("upscale", UPSCALER_URL), lambda model: run_upscale(model, image))
