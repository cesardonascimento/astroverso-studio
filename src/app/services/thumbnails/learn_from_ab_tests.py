from datetime import datetime, timezone
from io import BytesIO

from PIL import Image
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.claude import ImageInput
from app.config import CONTENT_DIR
from app.dependencies import read_object, thumbnail_generator
from app.lib.content import ReadMarkdown
from app.lib.thumbnail import LabelImage
from app.models import Thumbnail
from app.services.accounts import GetAccount
from app.services.costs import RecordLlmCall
from app.services.thumbnails.channel_style import LEARN_AB_STEP, LESSONS_KEY

MAX_TESTS = 12
MAX_LESSONS = 8


class Lesson(BaseModel):
    lesson: str
    tests: int


class Lessons(BaseModel):
    lessons: list[Lesson]
    reasoning: str


class LearnFromAbTests:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, account_id: int) -> str:
        account = GetAccount(self.session).execute(account_id)
        tested = [thumbnail for thumbnail in self.session.scalars(
            select(Thumbnail).where(Thumbnail.account_id == account_id).order_by(Thumbnail.id.desc()))
            if thumbnail.analysis.get("ab_test")][:MAX_TESTS]
        if not tested:
            return "nenhum teste A/B registrado"
        lines, images = [], []
        for number, thumbnail in enumerate(tested, start=1):
            lines.append(self._describe(number, thumbnail, images))
        system = ReadMarkdown().execute(CONTENT_DIR / "thumbnails" / "learn_ab.md").body
        current = (account.thumbnail_style or {}).get("notes", "")
        user = "\n\n".join([f"NOTAS ATUAIS DO CANAL:\n{current or '(nenhuma)'}", "TESTES:\n" + "\n\n".join(lines)])
        result = thumbnail_generator().execute(system, user, Lessons, images=images)
        RecordLlmCall(self.session).execute(None, LEARN_AB_STEP, result.usage)
        lessons = [{"lesson": item.lesson.strip(), "tests": item.tests} for item in result.value.lessons
                   if item.lesson.strip()][:MAX_LESSONS]
        account.thumbnail_style = {**(account.thumbnail_style or {}), LESSONS_KEY: {
            "items": lessons, "reasoning": result.value.reasoning.strip(), "tests": len(tested),
            "updated_at": datetime.now(timezone.utc).isoformat()}}
        return f"{len(lessons)} lição(ões) de {len(tested)} teste(s)"

    def _describe(self, number: int, thumbnail: Thumbnail, images: list[ImageInput]) -> str:
        test = thumbnail.analysis["ab_test"]
        version = next((item for item in thumbnail.versions if item.version == test["version"]), thumbnail.version)
        winner = max(test["shares"], key=lambda key: test["shares"][key])
        rows = [f"T{number}: vídeo \"{thumbnail.title or '(sem título)'}\", estilo {thumbnail.look.get('style', '?')}"]
        for key, share in test["shares"].items():
            variant = version.variants[int(key) - 1]
            mark = " (vencedora)" if key == winner else ""
            rows.append(f"  V{key}: {share:.1f}% do tempo de exibição{mark}; texto \"{variant.get('text', '')}\"; "
                        f"rótulo \"{variant.get('label', '')}\"")
            images.append(self._image(variant, f"T{number} V{key}"))
        return "\n".join(rows)

    def _image(self, variant: dict, label: str) -> ImageInput:
        data = b"".join(read_object().execute(variant.get("preview_key") or variant["image_key"]).chunks)
        picture = Image.open(BytesIO(data)).convert("RGB")
        picture.thumbnail((640, 360))
        buffer = BytesIO()
        LabelImage().execute(picture, label).save(buffer, "JPEG", quality=85)
        return ImageInput(buffer.getvalue())
