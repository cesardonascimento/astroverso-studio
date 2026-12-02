from app.algorithms.thumbnails import get_thumbnail_algorithm
from app.algorithms.thumbnails.shared import ResolveLook
from app.algorithms.thumbnails.shared.sample_material import SampleMaterial
from app.lib.thumbnail import Canvas, ComposeThumbnail, EncodeJpeg

PREVIEW_WIDTH, PREVIEW_HEIGHT = 1280, 720
PREVIEW_MAX_BYTES = 1_000_000


class RenderStylePreview:
    def execute(self, identity: dict) -> bytes:
        look = ResolveLook().execute(identity)
        algorithm = get_thumbnail_algorithm(look.style.algorithms[0])
        layers = algorithm.layout().execute(look, SampleMaterial().execute(look))
        image = ComposeThumbnail().execute(Canvas(PREVIEW_WIDTH, PREVIEW_HEIGHT), layers)
        return EncodeJpeg().execute(image, PREVIEW_MAX_BYTES)
