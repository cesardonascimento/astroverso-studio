from io import BytesIO

from sqlalchemy.orm import Session

from app.algorithms.thumbnails.base import ThumbnailLayout, ThumbnailMaterial
from app.algorithms.thumbnails.shared.files import store_image, thumbnail_key
from app.algorithms.thumbnails.shared.look import ThumbnailLook
from app.dependencies import upload_file
from app.lib.thumbnail import Canvas, ComposeThumbnail, EncodeJpeg
from app.models import Thumbnail, ThumbnailState, ThumbnailVersion
from app.services.catalog import GetNetwork

PREVIEW_SIZE = (640, 360)


class ComposeVersion:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, thumbnail: Thumbnail, look: ThumbnailLook, layout: ThumbnailLayout,
                materials: list[ThumbnailMaterial], variants: list[dict], kind: str,
                request: str | None = None) -> ThumbnailVersion:
        spec = GetNetwork().execute(thumbnail.look.get("network", "youtube")).thumbnail
        number = thumbnail.current_version + 1
        composed = []
        for index, (material, variant) in enumerate(zip(materials, variants)):
            image = ComposeThumbnail().execute(Canvas(spec.width, spec.height), layout.execute(look, material))
            folder = f"v{number}/variante-{index + 1}"
            image_key = upload_file().execute(BytesIO(EncodeJpeg().execute(image, spec.max_bytes)),
                                              thumbnail_key(thumbnail.id, f"{folder}.jpg"), "image/jpeg")
            image.thumbnail(PREVIEW_SIZE)
            preview_key = store_image(image, thumbnail_key(thumbnail.id, f"{folder}-mini.jpg"))
            composed.append({**variant, "image_key": image_key, "preview_key": preview_key})
        version = ThumbnailVersion(thumbnail_id=thumbnail.id, version=number, kind=kind, request=request,
                                   variants=composed)
        self.session.add(version)
        thumbnail.current_version = number
        thumbnail.state = ThumbnailState.READY
        return version
