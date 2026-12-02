from io import BytesIO

from app.algorithms.thumbnails.base import ThumbnailLayout, ThumbnailMaterial
from app.algorithms.thumbnails.shared.files import store_image, thumbnail_key
from app.algorithms.thumbnails.shared.look import ThumbnailLook
from app.dependencies import upload_file
from app.lib.thumbnail import Canvas, ComposeThumbnail, EncodeJpeg
from app.models import Thumbnail
from app.services.catalog import GetNetwork

PREVIEW_SIZE = (640, 360)


class RenderVariant:
    def execute(self, thumbnail: Thumbnail, version: int, index: int, look: ThumbnailLook, layout: ThumbnailLayout,
                material: ThumbnailMaterial, variant: dict) -> dict:
        spec = GetNetwork().execute(thumbnail.look.get("network", "youtube")).thumbnail
        image = ComposeThumbnail().execute(Canvas(spec.width, spec.height), layout.execute(look, material))
        folder = f"v{version}/variante-{index + 1}"
        image_key = upload_file().execute(BytesIO(EncodeJpeg().execute(image, spec.max_bytes)),
                                          thumbnail_key(thumbnail.id, f"{folder}.jpg"), "image/jpeg")
        image.thumbnail(PREVIEW_SIZE)
        preview_key = store_image(image, thumbnail_key(thumbnail.id, f"{folder}-mini.jpg"))
        return {**variant, "image_key": image_key, "preview_key": preview_key}
