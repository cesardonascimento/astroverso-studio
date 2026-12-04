from app.algorithms.thumbnails.base import ThumbnailMaterial
from app.algorithms.thumbnails.shared import (BuildBackground, BuildHeadline, BuildLabel, BuildLogo, BuildPerson,
                                              ThumbnailLook)
from app.lib.thumbnail import Box

PERSON = Box(0.2, 0.06, 0.6, 0.94)
COUNTER = Box(0.6, 0.04, 0.36, 0.17)
TEXT = Box(0.04, 0.72, 0.5, 0.22)


class StagedScene:
    def execute(self, look: ThumbnailLook, material: ThumbnailMaterial) -> list:
        layers = BuildBackground().execute(look, material.frames[0] if material.frames else None)
        if material.people:
            layers.append(BuildPerson().execute(look, material.people[0], PERSON, "center"))
        layers += BuildLabel().execute(look, material.label, COUNTER, align="right")
        if material.text.strip():
            layers.append(BuildHeadline().execute(look, material.text, TEXT, vertical="bottom", max_lines=1))
        return layers + BuildLogo().execute(look)
