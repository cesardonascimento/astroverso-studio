from PIL import Image

from cutout_service.keep_model import KeepModel
from cutout_service.resolve_model import CutoutChoice

CUDA_OPTIONS = {"cudnn_conv_algo_search": "HEURISTIC"}


def load_session(key: tuple):
    import onnxruntime
    from rembg import new_session
    model, device = key
    options = onnxruntime.SessionOptions()
    if device == "cuda":
        onnxruntime.preload_dlls()
        return new_session(model, sess_opts=options, providers=[("CUDAExecutionProvider", CUDA_OPTIONS),
                                                                "CPUExecutionProvider"])
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    return new_session(model, sess_opts=options, providers=["CPUExecutionProvider"])


def cut(session, image: Image.Image) -> Image.Image:
    from rembg import remove
    return remove(image.convert("RGB"), session=session).convert("RGBA")


class RemoveBackground:
    def __init__(self, keeper: KeepModel):
        self.keeper = keeper

    def execute(self, image: Image.Image, choice: CutoutChoice) -> Image.Image:
        return self.keeper.execute((choice.model, choice.device), lambda session: cut(session, image))
