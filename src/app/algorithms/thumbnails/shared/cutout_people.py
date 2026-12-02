from PIL import Image

from app.ai.cutout import RemoveBackground

MIN_COVERAGE = 0.03
MAX_COVERAGE = 0.9


class CutoutPeople:
    def __init__(self, remover: RemoveBackground):
        self.remover = remover

    def execute(self, frames: list[Image.Image]) -> list[Image.Image | None]:
        people = []
        for frame in frames:
            cutout = self.remover.execute(frame)
            people.append(cutout.image if MIN_COVERAGE <= cutout.coverage <= MAX_COVERAGE else None)
        return people
