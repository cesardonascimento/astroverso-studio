from PIL import Image

from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailMaterial, ThumbnailStep
from app.algorithms.thumbnails.quadros.layout import QuadrosLayout
from app.algorithms.thumbnails.shared import ResolveLook
from app.algorithms.thumbnails.shared.compose_version import ComposeVersion
from app.algorithms.thumbnails.shared.files import read_image, thumbnail_dir
from app.models import VersionKind
from app.services.acervo.fetch_media_file import fetch_media_file
from app.services.acervo.search_acervo import AcervoQuery, SearchAcervo


class ComposeVariants(ThumbnailStep):
    name = "compose"
    label = "Composição"

    def execute(self, context: ThumbnailContext) -> str:
        thumbnail = context.thumbnail
        look = ResolveLook().execute(thumbnail.look)
        materials, variants = [], []
        for index, (plan, takes) in enumerate(zip(thumbnail.analysis["variants"], thumbnail.analysis["takes"])):
            frames = [read_image(take["frame_key"]) for take in takes]
            people = [read_image(take["person_key"]) for take in takes if take.get("person_key")]
            background, background_path = self._background(context, plan.get("background_query", ""), index)
            materials.append(ThumbnailMaterial(text=plan["text"], people=people,
                                               frames=[background] if background else frames))
            variants.append({"text": plan["text"], "takes": takes, "background": background_path})
        ComposeVersion(context.session).execute(thumbnail, look, QuadrosLayout(), materials, variants,
                                                VersionKind.INITIAL)
        return f"{len(variants)} variante(s)"

    def _background(self, context: ThumbnailContext, query: str, index: int) -> tuple[Image.Image | None, str]:
        if not query.strip():
            return None, ""
        hits = SearchAcervo(context.session).execute(AcervoQuery(text=query, kind="image"), limit=1)
        if not hits:
            return None, ""
        folder = thumbnail_dir(context.workspace, context.thumbnail.id) / f"fundo-{index}"
        image = Image.open(fetch_media_file(hits[0].item, folder))
        image.load()
        return image, hits[0].item.path
