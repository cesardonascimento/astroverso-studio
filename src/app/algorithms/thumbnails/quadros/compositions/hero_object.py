from app.algorithms.thumbnails.base import ThumbnailMaterial
from app.algorithms.thumbnails.shared import (BuildBackground, BuildHeadline, BuildLabel, BuildLogo, BuildPerson,
                                              ThumbnailLook, shade)
from app.lib.thumbnail import Box, GradientLayer, PictureLayer

OBJECT = Box(0.03, 0.12, 0.6, 0.82)
PERSON = Box(0.58, 0.08, 0.42, 0.92)
TEXT = Box(0.04, 0.04, 0.55, 0.2)
LABEL = Box(0.04, 0.78, 0.3, 0.13)
OBJECT_OUTLINE = 0.012


class HeroObject:
    def execute(self, look: ThumbnailLook, material: ThumbnailMaterial) -> list:
        if material.background_source and material.frames:
            layers = [GradientLayer(start=shade(look.accent_color, 0.35), end="#0B0B0F", direction="horizontal"),
                      PictureLayer(material.frames[0], box=OBJECT, fit="contain", outline=OBJECT_OUTLINE,
                                   outline_color=look.highlight_color)]
        else:
            layers = BuildBackground().execute(look, material.frames[0] if material.frames else None)
        if material.people:
            layers.append(BuildPerson().execute(look, material.people[0], PERSON, "right"))
        if material.text.strip():
            layers.append(BuildHeadline().execute(look, material.text, TEXT, vertical="top", max_lines=1))
        layers += BuildLabel().execute(look, material.label, LABEL)
        return layers + BuildLogo().execute(look)
