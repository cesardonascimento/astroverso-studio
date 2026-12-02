from app.algorithms.thumbnails.base import ThumbnailMaterial
from app.algorithms.thumbnails.shared.look import ThumbnailLook
from app.lib.thumbnail import DrawSilhouette

SAMPLE_TEXTS = {"antes-depois": "ANTES | *DEPOIS*", "montagem": "OLHA *ISSO*"}
DEFAULT_TEXT = "ISSO MUDA *TUDO*"


class SampleMaterial:
    def execute(self, look: ThumbnailLook) -> ThumbnailMaterial:
        person = look.reference_person or DrawSilhouette().execute(600, 800, "#8A8F98")
        return ThumbnailMaterial(text=SAMPLE_TEXTS.get(look.style.composition, DEFAULT_TEXT),
                                 people=[person, person.copy()])
