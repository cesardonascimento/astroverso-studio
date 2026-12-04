from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailStep
from app.algorithms.thumbnails.shared.cutout_people import CutoutPeople
from app.algorithms.thumbnails.shared.cutout_take import CutoutTake
from app.dependencies import remove_background


class CutoutTakes(ThumbnailStep):
    name = "cutout"
    tool = "cutout"
    label = "Recorte"

    def execute(self, context: ThumbnailContext) -> str:
        thumbnail = context.thumbnail
        cutter = CutoutTake(CutoutPeople(remove_background()))
        takes = [[cutter.execute(take) if take.get("has_person", True) else {**take, "person_key": None}
                  for take in variant] for variant in thumbnail.analysis["takes"]]
        thumbnail.analysis = {**thumbnail.analysis, "takes": takes}
        found = sum(1 for variant in takes for take in variant if take["person_key"])
        return f"{found} pessoa(s) recortada(s)"
