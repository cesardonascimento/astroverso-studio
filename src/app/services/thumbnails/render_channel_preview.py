from app.algorithms.thumbnails import get_thumbnail_algorithm
from app.algorithms.thumbnails.shared import ResolveLook
from app.algorithms.thumbnails.shared.sample_material import SampleMaterial
from app.lib.thumbnail import Canvas, ComposeThumbnail, EncodeJpeg
from app.models import Account

PREVIEW_WIDTH, PREVIEW_HEIGHT = 1280, 720
PREVIEW_MAX_BYTES = 1_000_000


class RenderChannelPreview:
    def execute(self, account: Account) -> bytes:
        identity = account.thumbnail_style or {}
        if not identity.get("style"):
            raise LookupError("o canal ainda não tem estilo de thumb")
        look = ResolveLook().execute(identity)
        algorithm = get_thumbnail_algorithm(look.style.algorithms[0])
        layers = algorithm.layout().execute(look, SampleMaterial().execute(look))
        image = ComposeThumbnail().execute(Canvas(PREVIEW_WIDTH, PREVIEW_HEIGHT), layers)
        return EncodeJpeg().execute(image, PREVIEW_MAX_BYTES)
