from PIL import Image

from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailMaterial
from app.algorithms.thumbnails.shared.files import read_image, thumbnail_dir
from app.services.acervo.fetch_media_file import fetch_media_file
from app.services.acervo.search_acervo import AcervoQuery, SearchAcervo


class BuildQuadrosMaterial:
    def __init__(self, context: ThumbnailContext):
        self.context = context

    def execute(self, index: int, text: str, takes: list[dict], query: str) -> tuple[ThumbnailMaterial, str]:
        frames = [read_image(take["frame_key"]) for take in takes]
        people = [read_image(take["person_key"]) for take in takes if take.get("person_key")]
        background, background_path = self._background(query, index)
        material = ThumbnailMaterial(text=text, people=people, frames=[background] if background else frames)
        return material, background_path

    def _background(self, query: str, index: int) -> tuple[Image.Image | None, str]:
        if not query.strip():
            return None, ""
        hits = SearchAcervo(self.context.session).execute(AcervoQuery(text=query, kind="image"), limit=1)
        if not hits:
            return None, ""
        folder = thumbnail_dir(self.context.workspace, self.context.thumbnail.id) / f"fundo-{index}"
        image = Image.open(fetch_media_file(hits[0].item, folder))
        image.load()
        return image, hits[0].item.path
