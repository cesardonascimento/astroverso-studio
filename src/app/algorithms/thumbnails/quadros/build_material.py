from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailMaterial
from app.algorithms.thumbnails.shared.files import read_image, thumbnail_dir
from app.services.acervo.resolve_material import ResolveMaterial


class BuildQuadrosMaterial:
    def __init__(self, context: ThumbnailContext):
        self.context = context

    def execute(self, index: int, text: str, takes: list[dict], query: str,
                fallback_background_key: str | None = None, label: str = "") -> tuple[ThumbnailMaterial, str]:
        frames = [read_image(take["frame_key"]) for take in takes]
        people = [read_image(take["person_key"]) for take in takes if take.get("person_key")]
        folder = thumbnail_dir(self.context.workspace, self.context.thumbnail.id) / f"fundo-{index}"
        subject = ResolveMaterial(self.context.session, self.context.workspace).execute(query, folder)
        if subject is not None:
            background, background_path, background_source = subject.image, subject.path, subject.path
        elif fallback_background_key:
            background, background_path = read_image(fallback_background_key), fallback_background_key
            background_source = ""
        else:
            background, background_path, background_source = None, "", ""
        material = ThumbnailMaterial(text=text, people=people, frames=[background] if background else frames,
                                     background_source=background_source, label=label)
        return material, background_path
