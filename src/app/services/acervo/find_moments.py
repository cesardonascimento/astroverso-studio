import json
from pathlib import Path

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai.claude import ImageInput
from app.config import CONTENT_DIR
from app.services.settings import studio_settings
from app.dependencies import acervo_describer
from app.lib.content import ReadMarkdown
from app.lib.ffmpeg import BuildContactSheets
from app.models import MediaItem
from app.services.costs import RecordLlmCall

MOMENTS_STEP = "acervo.moments"
MIN_SECONDS = 60
AUTOMATIC_MAX_SECONDS = 600
BASE_INTERVAL = 5
FRAMES_PER_SHEET = 12
MAX_SHEETS = 30


class MomentOutput(BaseModel):
    start: float
    end: float
    title: str
    description: str
    tags: list[str]


class MomentsOutput(BaseModel):
    moments: list[MomentOutput]


def has_moments(item: MediaItem) -> bool:
    return item.kind == "video" and (item.duration or 0) > MIN_SECONDS


def frame_interval(duration: float) -> float:
    return max(BASE_INTERVAL, duration / (FRAMES_PER_SHEET * MAX_SHEETS))


class FindMoments:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, item: MediaItem, source: Path, folder: Path) -> list[dict]:
        duration = item.duration or 0
        interval = frame_interval(duration)
        times = [interval * (index + 0.5) for index in range(int(duration // interval))]
        tile_width = 320 if (item.width or 0) >= (item.height or 0) else 200
        sheets = BuildContactSheets().execute(source, folder / "folhas", times, tile_width)
        result = acervo_describer().execute(self._system(), self._user(item, interval, len(sheets)), MomentsOutput,
                                            images=[ImageInput(sheet.read_bytes()) for sheet in sheets])
        RecordLlmCall(self.session).execute(None, MOMENTS_STEP, result.usage, media_item=item)
        return self._clean(result.value.moments, duration)

    def _clean(self, moments: list[MomentOutput], duration: float) -> list[dict]:
        cleaned = []
        for moment in sorted(moments, key=lambda moment: moment.start):
            start, end = max(0.0, moment.start), min(duration, moment.end)
            if end - start < 1:
                continue
            cleaned.append({"start": round(start, 1), "end": round(end, 1), "title": moment.title.strip()[:200],
                            "description": moment.description.strip(),
                            "tags": sorted({tag.strip().lower() for tag in moment.tags if tag.strip()})})
        return cleaned

    def _system(self) -> str:
        return ReadMarkdown().execute(CONTENT_DIR / "acervo" / "moments.md").body

    def _user(self, item: MediaItem, interval: float, sheets: int) -> str:
        details = {"title": item.title, "description": item.description, "tags": item.tags}
        return "\n".join([f"Idioma: {studio_settings().content_language}", f"Arquivo: {item.path}",
                          f"Duração: {item.duration:.1f} s", f"Intervalo entre quadros: {interval:.1f} s",
                          f"Folhas de contato: {sheets}",
                          "Ficha atual: " + json.dumps(details, ensure_ascii=False)])
