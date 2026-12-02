from app.algorithms.thumbnails.shared.cutout_people import CutoutPeople
from app.algorithms.thumbnails.shared.files import read_image, store_image


class CutoutTake:
    def __init__(self, cutter: CutoutPeople):
        self.cutter = cutter

    def execute(self, take: dict) -> dict:
        options = [dict(option) for option in take.get("options", [])]
        chosen = options[take["option"]] if options and take.get("option") is not None else None
        if chosen is not None and "person_key" in chosen:
            return {**take, "options": options, "person_key": chosen["person_key"]}
        person = self.cutter.execute([read_image(take["frame_key"])])[0]
        person_key = store_image(person, take["frame_key"].replace(".jpg", "-pessoa.png"), "PNG") if person else None
        if chosen is not None:
            chosen["person_key"] = person_key
        return {**take, "options": options, "person_key": person_key}
