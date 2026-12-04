from app.algorithms.thumbnails.base import ThumbnailMaterial
from app.algorithms.thumbnails.shared import BuildBackground, BuildHeadline, BuildLogo, BuildPerson, ThumbnailLook
from app.lib.thumbnail import Box, LabelLayer, ShapeLayer

HALVES = (Box(0, 0, 0.5, 1), Box(0.5, 0, 0.5, 1))
SIDES = ("left", "right")
LABELS = (Box(0.03, 0.04, 0.42, 0.2), Box(0.55, 0.04, 0.42, 0.2))
VERSUS = Box(0.4, 0.36, 0.2, 0.32)


class FaceOff:
    def execute(self, look: ThumbnailLook, material: ThumbnailMaterial) -> list:
        labels = [part.strip() for part in material.text.split("|")] + ["", ""]
        layers = []
        for index, half in enumerate(HALVES):
            frame = material.frames[index] if index < len(material.frames) else None
            layers += BuildBackground().execute(look, frame, half)
            if index < len(material.people):
                layers.append(BuildPerson().execute(look, material.people[index], half, SIDES[1 - index]))
            if labels[index]:
                layers.append(BuildHeadline().execute(look, labels[index], LABELS[index], align=SIDES[index],
                                                      vertical="top", max_lines=1))
        layers.append(ShapeLayer("line", Box(0.497, 0, 0.006, 1), look.accent_color))
        layers.append(LabelLayer("vs", "VS", look.font, VERSUS, fill=look.accent_color, color=look.text_color))
        return layers + BuildLogo().execute(look)
