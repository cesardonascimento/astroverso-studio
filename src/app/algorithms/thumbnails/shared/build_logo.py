from app.algorithms.thumbnails.shared.look import ThumbnailLook
from app.lib.thumbnail import Box, PictureLayer

SIZE = 0.16
MARGIN = 0.03


class BuildLogo:
    def execute(self, look: ThumbnailLook) -> list[PictureLayer]:
        if look.logo is None:
            return []
        vertical, horizontal = look.logo_position.split("-")
        width, height = SIZE * 9 / 16, SIZE
        x = MARGIN * 9 / 16 if horizontal == "esquerdo" else 1 - MARGIN * 9 / 16 - width
        y = MARGIN if vertical == "superior" else 1 - MARGIN - height
        side = "left" if horizontal == "esquerdo" else "right"
        anchor = "top" if vertical == "superior" else "bottom"
        return [PictureLayer(look.logo, box=Box(x, y, width, height), fit="contain", horizontal=side,
                             vertical=anchor)]
