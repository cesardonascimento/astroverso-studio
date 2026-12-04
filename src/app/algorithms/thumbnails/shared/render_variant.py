from dataclasses import asdict
from io import BytesIO

from app.algorithms.thumbnails.base import ThumbnailLayout, ThumbnailMaterial
from app.algorithms.thumbnails.shared.files import store_image, thumbnail_key
from app.algorithms.thumbnails.shared.look import ThumbnailLook
from app.dependencies import upload_file
from app.algorithms.thumbnails.shared.finish_layers import FinishLayers
from app.algorithms.thumbnails.shared.harmonize_layers import HarmonizeLayers
from app.lib.thumbnail import Canvas, CheckLegibility, ComposeThumbnail, EncodeJpeg
from app.models import Thumbnail
from app.services.catalog import GetNetwork

PREVIEW_SIZE = (640, 360)


class RenderVariant:
    def execute(self, thumbnail: Thumbnail, version: int, index: int, look: ThumbnailLook, layout: ThumbnailLayout,
                material: ThumbnailMaterial, variant: dict) -> dict:
        spec = GetNetwork().execute(thumbnail.look.get("network", "youtube")).thumbnail
        canvas = Canvas(spec.width, spec.height)
        layers = FinishLayers().execute(look, layout.execute(look, material))
        checks = [asdict(check) for check in CheckLegibility().execute(canvas, layers)]
        final_layers, harmonized = HarmonizeLayers().execute(canvas, layers)
        image = ComposeThumbnail().execute(canvas, final_layers)
        folder = f"v{version}/variante-{index + 1}"
        image_key = upload_file().execute(BytesIO(EncodeJpeg().execute(image, spec.max_bytes)),
                                          thumbnail_key(thumbnail.id, f"{folder}.jpg"), "image/jpeg")
        image.thumbnail(PREVIEW_SIZE)
        preview_key = store_image(image, thumbnail_key(thumbnail.id, f"{folder}-mini.jpg"))
        return {**variant, "image_key": image_key, "preview_key": preview_key, "checks": checks,
                "harmonized": harmonized}
