from PIL import Image

from app.algorithms.thumbnails.shared.look import ThumbnailLook
from app.lib.thumbnail import Box, PictureLayer

REFERENCE_HEIGHT = 720
RIM = 0.006
SHADOW = 0.02


class BuildPerson:
    def execute(self, look: ThumbnailLook, person: Image.Image, box: Box, side: str) -> PictureLayer:
        scale = float(look.setting("person_scale", 0.9))
        top = box.y + box.height * (1 - scale)
        return PictureLayer(person, box=Box(box.x, top, box.width, box.height * scale), fit="contain",
                            horizontal=side if side in ("left", "right") else "center", vertical="bottom",
                            outline=float(look.setting("person_outline", 0)) / REFERENCE_HEIGHT,
                            outline_color="#FFFFFF", rim=RIM if look.setting("finish", "vivid") != "off" else 0,
                            rim_color=look.setting("rim_color", "#FFFFFF"),
                            shadow=SHADOW if look.setting("finish", "vivid") != "off" else 0, role="person")
