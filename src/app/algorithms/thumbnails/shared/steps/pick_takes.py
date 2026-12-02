from io import BytesIO
from pathlib import Path

from PIL import Image
from pydantic import BaseModel

from app.ai.claude import ImageInput
from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailStep
from app.algorithms.thumbnails.shared.files import store_image, thumbnail_dir, thumbnail_key
from app.algorithms.thumbnails.shared.steps.fetch_source import LocalVideo
from app.config import CONTENT_DIR
from app.dependencies import generate_structured
from app.lib.content import ReadMarkdown
from app.lib.ffmpeg import ExtractFrames
from app.lib.thumbnail import LabelImage, MeasureSharpness
from app.services.costs import RecordLlmCall

OFFSETS = (-1.0, -0.5, 0.0, 0.5, 1.0)
OPTIONS = 3
FULL_WIDTH = 3840


class Pick(BaseModel):
    group: int
    option: int
    reason: str


class Picks(BaseModel):
    picks: list[Pick]


class PickTakes(ThumbnailStep):
    name = "pick"
    label = "Escolha dos quadros"

    def execute(self, context: ThumbnailContext) -> str:
        thumbnail = context.thumbnail
        video = LocalVideo().execute(context)
        duration = float(thumbnail.source.get("duration_s") or 0)
        folder = thumbnail_dir(context.workspace, thumbnail.id) / "candidatos"
        groups = []
        for variant_index, variant in enumerate(thumbnail.analysis["variants"]):
            for moment_index, moment in enumerate(variant["moments"]):
                times = sorted({round(min(max(moment + offset, 0), max(duration - 0.2, 0)), 2) for offset in OFFSETS})
                frames = ExtractFrames().execute(video, folder / f"{variant_index}-{moment_index}", times, FULL_WIDTH)
                groups.append(self._sharpest(variant_index, variant["text"], list(zip(times, frames))))
        picks = self._ask(context, groups)
        takes = [[] for _ in thumbnail.analysis["variants"]]
        for number, group in enumerate(groups, start=1):
            pick = picks.get(number)
            time, frame = group["options"][pick.option - 1 if pick else 0]
            variant_takes = takes[group["variant"]]
            name = f"takes/{group['variant']}-{len(variant_takes)}.jpg"
            key = store_image(Image.open(frame).convert("RGB"), thumbnail_key(thumbnail.id, name))
            variant_takes.append({"time": time, "frame_key": key, "reason": pick.reason if pick else ""})
        thumbnail.analysis = {**thumbnail.analysis, "takes": takes}
        return f"{len(groups)} quadro(s) escolhido(s)"

    def _sharpest(self, variant: int, text: str, options: list[tuple[float, Path]]) -> dict:
        ranked = sorted(options, key=lambda option: MeasureSharpness().execute(Image.open(option[1])), reverse=True)
        return {"variant": variant, "text": text, "options": ranked[:OPTIONS]}

    def _ask(self, context: ThumbnailContext, groups: list[dict]) -> dict[int, Pick]:
        images, lines = [], []
        for number, group in enumerate(groups, start=1):
            lines.append(f"G{number}: variante com o texto \"{group['text']}\", {len(group['options'])} opções")
            for option, (_, frame) in enumerate(group["options"], start=1):
                buffer = BytesIO()
                LabelImage().execute(Image.open(frame), f"G{number} O{option}").save(buffer, "JPEG", quality=85)
                images.append(ImageInput(buffer.getvalue()))
        prompt = ReadMarkdown().execute(CONTENT_DIR / "thumbnails" / "pick.md").body
        result = generate_structured().execute(prompt, "GRUPOS:\n" + "\n".join(lines), Picks, images=images)
        RecordLlmCall(context.session).execute(None, self.name, result.usage, thumbnail=context.thumbnail)
        return {pick.group: pick for pick in result.value.picks
                if 1 <= pick.group <= len(groups) and 1 <= pick.option <= len(groups[pick.group - 1]["options"])}
