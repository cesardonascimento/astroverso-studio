import logging
from dataclasses import dataclass
from functools import lru_cache

from PIL import Image

log = logging.getLogger(__name__)
MARGIN = 0.02


@dataclass
class Cutout:
    image: Image.Image
    coverage: float


@lru_cache(maxsize=2)
def _session(model: str, device: str):
    import onnxruntime
    from rembg import new_session
    options = onnxruntime.SessionOptions()
    if device == "cuda":
        onnxruntime.preload_dlls()
        return new_session(model, sess_opts=options, providers=["CUDAExecutionProvider", "CPUExecutionProvider"])
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    return new_session(model, sess_opts=options, providers=["CPUExecutionProvider"])


class RemoveBackground:
    def __init__(self, model: str, device: str):
        self.model = model
        self.device = device

    def execute(self, image: Image.Image) -> Cutout:
        try:
            cut = self._remove(image)
        except Exception as error:
            if self.device != "cuda":
                raise
            log.warning("recorte na GPU falhou (%s); seguindo na CPU", error)
            self.device = "cpu"
            cut = self._remove(image)
        alpha = cut.getchannel("A")
        coverage = sum(alpha.point(lambda value: 1 if value > 127 else 0).getdata()) / (alpha.width * alpha.height)
        return Cutout(image=self._crop(cut), coverage=coverage)

    def _remove(self, image: Image.Image) -> Image.Image:
        from rembg import remove
        session = _session(self.model, self.device)
        return remove(image.convert("RGB"), session=session).convert("RGBA")

    def _crop(self, cut: Image.Image) -> Image.Image:
        box = cut.getchannel("A").point(lambda value: 255 if value > 16 else 0).getbbox()
        if box is None:
            return cut
        margin_x, margin_y = round(cut.width * MARGIN), round(cut.height * MARGIN)
        return cut.crop((max(box[0] - margin_x, 0), max(box[1] - margin_y, 0), min(box[2] + margin_x, cut.width),
                         min(box[3] + margin_y, cut.height)))
