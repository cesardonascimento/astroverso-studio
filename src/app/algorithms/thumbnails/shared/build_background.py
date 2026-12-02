from PIL import Image

from app.algorithms.thumbnails.shared.colors import shade
from app.algorithms.thumbnails.shared.look import ThumbnailLook
from app.lib.thumbnail import FULL, Box, GradientLayer, PictureLayer

BLURRED = "quadro-desfocado"


class BuildBackground:
    def execute(self, look: ThumbnailLook, picture: Image.Image | None, box: Box = FULL) -> list:
        if picture is None:
            return [GradientLayer(start=shade(look.accent_color, 0.55), end="#0B0B0F", box=box)]
        if look.setting("background", BLURRED) == BLURRED:
            return [PictureLayer(picture, box=box, blur=0.012, darken=0.4)]
        return [PictureLayer(picture, box=box, darken=0.15)]
