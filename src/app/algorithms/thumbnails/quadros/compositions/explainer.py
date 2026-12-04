from app.algorithms.thumbnails.base import ThumbnailMaterial
from app.algorithms.thumbnails.shared import (BuildBackground, BuildHeadline, BuildLabel, BuildLogo, BuildPerson,
                                              ThumbnailLook)
from app.lib.thumbnail import Box, GradientLayer

PERSON = Box(0.6, 0.1, 0.4, 0.9)
LABEL = Box(0.03, 0.05, 0.4, 0.16)
TEXT = Box(0.04, 0.24, 0.56, 0.5)
SHADE = Box(0, 0, 0.7, 1)


class Explainer:
    def execute(self, look: ThumbnailLook, material: ThumbnailMaterial) -> list:
        layers = BuildBackground().execute(look, material.frames[0] if material.frames else None)
        layers.append(GradientLayer(start="#000000B4", end="#00000000", box=SHADE, direction="horizontal"))
        if material.people:
            layers.append(BuildPerson().execute(look, material.people[0], PERSON, "right"))
        layers += BuildLabel().execute(look, material.label, LABEL)
        if material.text.strip():
            layers.append(BuildHeadline().execute(look, material.text, TEXT, vertical="top", max_lines=2))
        return layers + BuildLogo().execute(look)
