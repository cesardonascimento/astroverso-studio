from pathlib import Path

from PIL import Image

from app.ai.image_api import ImageApiUnavailable
from app.ai.imagegen import ImagegenUnavailable
from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailMaterial
from app.algorithms.thumbnails.shared.harmonize_layers import generating, harmonizing
from app.algorithms.thumbnails.shared.material_painters import ApiPainter, LocalPainter
from app.algorithms.thumbnails.shared.pick_material import PickMaterial
from app.algorithms.thumbnails.shared.files import read_image, store_image, thumbnail_dir
from app.dependencies import image_api, image_generator, image_upscaler, segment_objects
from app.services.acervo.cut_out_object import CutOutObject
from app.services.acervo.generate_material import GenerateMaterial
from app.services.acervo.resolve_material import ResolvedMaterial, ResolveMaterial
from app.services.tools import tool_ready


class BuildQuadrosMaterial:
    def __init__(self, context: ThumbnailContext):
        self.context = context

    def execute(self, index: int, text: str, takes: list[dict], query: str,
                fallback_background_key: str | None = None, label: str = "",
                object_query: str = "", image_prompt: str = "",
                subject_key: str | None = None, bank_query: str = "",
                scene: str = "") -> tuple[ThumbnailMaterial, str]:
        frames = [read_image(take["frame_key"]) for take in takes]
        people = [self._person(take) for take in takes if take.get("person_key")]
        folder = thumbnail_dir(self.context.workspace, self.context.thumbnail.id) / f"fundo-{index}"
        subject = (ResolvedMaterial(read_image(subject_key), subject_key, "vídeo") if subject_key
                   else ResolveMaterial(self.context.session, self.context.workspace).execute(
                       query, folder, bank_query, PickMaterial(self.context, query, scene).execute))
        if subject is None and (generating() or image_api() is not None):
            subject = self._generate(query, image_prompt, folder)
        if subject is not None and object_query.strip() and tool_ready("segment"):
            subject = CutOutObject(self.context.session, segment_objects()).execute(subject, object_query,
                                                                                   folder / "recorte") or subject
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

    def _person(self, take: dict) -> Image.Image:
        if take.get("person_hd_key"):
            return read_image(take["person_hd_key"])
        person = read_image(take["person_key"])
        if not harmonizing():
            return person
        try:
            sharp = image_upscaler().execute(person)
        except ImagegenUnavailable:
            return person
        take["person_hd_key"] = store_image(sharp, take["person_key"].rsplit(".", 1)[0] + "-hd.png", "PNG")
        return sharp

    def _generate(self, query: str, prompt: str, folder: Path) -> ResolvedMaterial | None:
        api = image_api()
        painter = ApiPainter(api, self.context) if api is not None else LocalPainter(image_generator())
        try:
            return GenerateMaterial(self.context.session, painter).execute(query, prompt, folder / "gerado")
        except (ImagegenUnavailable, ImageApiUnavailable):
            return None
