from PIL import Image

from app.ai.cutout import RemoveBackground

MIN_COVERAGE = 0.03
MAX_COVERAGE = 0.9


class CutoutPeople:
    def __init__(self, remover: RemoveBackground):
        self.remover = remover

    def execute(self, frames: list[Image.Image]) -> list[Image.Image]:
        people = []
        for frame in frames:
            cutout = self.remover.execute(frame)
            if MIN_COVERAGE <= cutout.coverage <= MAX_COVERAGE:
                people.append(cutout.image)
        return people
