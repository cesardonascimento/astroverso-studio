from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailStep
from app.algorithms.thumbnails.shared.cutout_people import CutoutPeople
from app.algorithms.thumbnails.shared.files import read_image, store_image
from app.dependencies import remove_background


class CutoutTakes(ThumbnailStep):
    name = "cutout"
    label = "Recorte"

    def execute(self, context: ThumbnailContext) -> str:
        thumbnail = context.thumbnail
        cutter = CutoutPeople(remove_background())
        takes = [[dict(take) for take in variant] for variant in thumbnail.analysis["takes"]]
        found = 0
        for variant in takes:
            people = cutter.execute([read_image(take["frame_key"]) for take in variant])
            for take, person in zip(variant, people):
                take["person_key"] = (store_image(person, take["frame_key"].replace(".jpg", "-pessoa.png"), "PNG")
                                      if person else None)
                found += person is not None
        thumbnail.analysis = {**thumbnail.analysis, "takes": takes}
        return f"{found} pessoa(s) recortada(s)"
