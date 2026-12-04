from app.algorithms.thumbnails.base import ThumbnailMaterial
from app.algorithms.thumbnails.shared import (BuildBackground, BuildHeadline, BuildLabel, BuildLogo, BuildPerson,
                                              ThumbnailLook)
from app.lib.thumbnail import Box, ShapeLayer

PEOPLE = {"left": Box(0, 0, 0.45, 1), "right": Box(0.55, 0, 0.45, 1)}
TEXT_AREAS = {"left": Box(0.04, 0.06, 0.5, 0.4), "right": Box(0.46, 0.06, 0.5, 0.4)}
LABELS = {"left": Box(0.04, 0.78, 0.36, 0.14), "right": Box(0.6, 0.78, 0.36, 0.14)}
ARROWS = {"left": (Box(0.36, 0.5, 0.16, 0.2), "left"), "right": (Box(0.48, 0.5, 0.16, 0.2), "right")}


class Montage:
    def execute(self, look: ThumbnailLook, material: ThumbnailMaterial) -> list:
        person_side = look.setting("person_side", "left")
        text_side = "right" if person_side == "left" else "left"
        layers = BuildBackground().execute(look, material.frames[0] if material.frames else None)
        if material.people:
            layers.append(BuildPerson().execute(look, material.people[0], PEOPLE[person_side], person_side))
        if material.text.strip():
            layers.append(BuildHeadline().execute(look, material.text, TEXT_AREAS[text_side], align=text_side,
                                                  vertical="top"))
        layers += BuildLabel().execute(look, material.label, LABELS[text_side], align=text_side)
        if material.background_source:
            box, direction = ARROWS[text_side]
            layers.append(ShapeLayer("arrow", box, look.accent_color, direction=direction))
        return layers + BuildLogo().execute(look)
