from app.algorithms.thumbnails.base import ThumbnailMaterial
from app.algorithms.thumbnails.shared import BuildBackground, BuildHeadline, BuildLogo, BuildPerson, ThumbnailLook
from app.lib.thumbnail import Box, ShapeLayer

HALVES = (Box(0, 0, 0.5, 1), Box(0.5, 0, 0.5, 1))
LABELS = (Box(0.03, 0.05, 0.44, 0.24), Box(0.53, 0.05, 0.44, 0.24))
PERSON_TOP = 0.3


class BeforeAfter:
    def execute(self, look: ThumbnailLook, material: ThumbnailMaterial) -> list:
        labels = [part.strip() for part in material.text.split("|")] + ["", ""]
        layers = []
        for index, half in enumerate(HALVES):
            frame = material.frames[index] if index < len(material.frames) else None
            layers += BuildBackground().execute(look, frame, half)
            if index < len(material.people):
                area = Box(half.x, PERSON_TOP, half.width, 1 - PERSON_TOP)
                layers.append(BuildPerson().execute(look, material.people[index], area, "center"))
            if labels[index]:
                layers.append(BuildHeadline().execute(look, labels[index], LABELS[index], align="center",
                                                      vertical="top", max_lines=1))
        layers.append(ShapeLayer("line", Box(0.497, 0, 0.006, 1), look.accent_color))
        layers.append(ShapeLayer("arrow", Box(0.44, 0.42, 0.12, 0.16), look.accent_color))
        return layers + BuildLogo().execute(look)
