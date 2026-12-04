from app.algorithms.thumbnails.base import ThumbnailMaterial
from app.algorithms.thumbnails.shared import BuildBackground, BuildHeadline, BuildLogo, BuildPerson, ThumbnailLook
from app.lib.thumbnail import Box

HALVES = {"left": Box(0, 0, 0.5, 1), "right": Box(0.5, 0, 0.5, 1)}
TEXT_AREAS = {"left": Box(0.04, 0.08, 0.5, 0.84), "right": Box(0.46, 0.08, 0.5, 0.84)}


class FaceAndText:
    def execute(self, look: ThumbnailLook, material: ThumbnailMaterial) -> list:
        person_side = look.setting("person_side", "right")
        text_side = "left" if person_side == "right" else "right"
        layers = BuildBackground().execute(look, material.frames[0] if material.frames else None)
        if material.people:
            layers.append(BuildPerson().execute(look, material.people[0], HALVES[person_side], person_side))
        if material.text.strip():
            layers.append(BuildHeadline().execute(look, material.text, TEXT_AREAS[text_side], align=text_side))
        return layers + BuildLogo().execute(look)
