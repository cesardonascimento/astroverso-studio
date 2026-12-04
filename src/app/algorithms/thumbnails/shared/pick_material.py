from io import BytesIO

from PIL import Image
from pydantic import BaseModel

from app.ai.claude import ImageInput
from app.algorithms.thumbnails.base import ThumbnailContext
from app.config import CONTENT_DIR
from app.dependencies import thumbnail_generator
from app.lib.content import ReadMarkdown
from app.lib.thumbnail import LabelImage
from app.services.acervo.resolve_material import MaterialCandidate
from app.services.costs import RecordLlmCall

PICK_MATERIAL_STEP = "material"


class MaterialPick(BaseModel):
    option: int
    reason: str


class PickMaterial:
    def __init__(self, context: ThumbnailContext, query: str, scene: str):
        self.context = context
        self.query = query
        self.scene = scene

    def execute(self, candidates: list[MaterialCandidate]) -> int | None:
        images, lines, shown = [], [], []
        for index, candidate in enumerate(candidates):
            number = len(shown) + 1
            try:
                with Image.open(candidate.preview) as picture:
                    labeled = LabelImage().execute(picture, f"O{number}")
            except OSError:
                continue
            shown.append(index)
            buffer = BytesIO()
            labeled.save(buffer, "JPEG", quality=80)
            images.append(ImageInput(buffer.getvalue()))
            lines.append(f"O{number}: {candidate.origin}, \"{candidate.description}\"")
        if not images:
            return None
        prompt = ReadMarkdown().execute(CONTENT_DIR / "thumbnails" / "pick_material.md").body
        brief = f"BUSCA: {self.query}\nCENA: {self.scene or self.query}\nOPÇÕES:\n" + "\n".join(lines)
        result = thumbnail_generator().execute(prompt, brief, MaterialPick, images=images)
        RecordLlmCall(self.context.session).execute(None, PICK_MATERIAL_STEP, result.usage,
                                                    thumbnail=self.context.thumbnail)
        option = result.value.option
        return shown[option - 1] if 1 <= option <= len(shown) else None
