from app.algorithms.thumbnails.base import ThumbnailAlgorithm
from app.algorithms.thumbnails.quadros.layout import QuadrosLayout

QUADROS = ThumbnailAlgorithm(
    id="quadros",
    name="Quadros do vídeo",
    description="Monta a thumb com quadros reais do vídeo: a pessoa recortada no momento mais expressivo, o fundo, "
                "o texto chamariz e o logo do canal.",
    layout=QuadrosLayout,
)
