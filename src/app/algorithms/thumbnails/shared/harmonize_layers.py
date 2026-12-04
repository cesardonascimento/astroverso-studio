import logging

from PIL import Image

from app.ai.imagegen import ImagegenUnavailable
from app.config import CONTENT_DIR
from app.dependencies import image_editor, image_upscaler
from app.lib.content import ReadMarkdown
from app.lib.thumbnail import Canvas, ComposeThumbnail, LabelLayer, PictureLayer, ShapeLayer, TextLayer
from app.services.settings import studio_settings
from app.services.tools import tool_ready

log = logging.getLogger(__name__)
ON_TOP = (TextLayer, LabelLayer, ShapeLayer)


def harmonizing() -> bool:
    return studio_settings().thumbnail_harmonize == "on" and tool_ready("imagegen")


def generating() -> bool:
    return studio_settings().thumbnail_generate == "on" and tool_ready("imagegen")


class HarmonizeLayers:
    def execute(self, canvas: Canvas, layers: list) -> tuple[list, bool]:
        if not harmonizing():
            return layers, False
        split = next((index for index, layer in enumerate(layers) if isinstance(layer, ON_TOP)), len(layers))
        base, top = layers[:split], layers[split:]
        if not base:
            return layers, False
        prompt = ReadMarkdown().execute(CONTENT_DIR / "thumbnails" / "harmonize.md").body
        try:
            edited = image_editor().execute([ComposeThumbnail().execute(canvas, base)], prompt)
            sharp = image_upscaler().execute(edited)
        except ImagegenUnavailable as error:
            log.warning("thumb sem harmonização: %s", error)
            return layers, False
        picture = sharp.convert("RGB").resize((canvas.width, canvas.height), Image.Resampling.LANCZOS)
        return [PictureLayer(picture), *top], True
