from app.algorithms.thumbnails.base import ThumbnailLayout, ThumbnailMaterial
from app.algorithms.thumbnails.quadros.compositions import COMPOSITIONS
from app.algorithms.thumbnails.shared import ThumbnailLook


class QuadrosLayout(ThumbnailLayout):
    def execute(self, look: ThumbnailLook, material: ThumbnailMaterial) -> list:
        composition = COMPOSITIONS.get(look.style.composition)
        if composition is None:
            raise LookupError(f"composição desconhecida no algoritmo quadros: {look.style.composition}")
        return composition().execute(look, material)
