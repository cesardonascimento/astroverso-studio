from io import BytesIO

from PIL import Image
from pydantic import BaseModel

from app.ai.claude import ImageInput
from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailStep
from app.algorithms.thumbnails.shared.files import thumbnail_dir
from app.algorithms.thumbnails.shared.sharpest_frames import SharpestFrames
from app.algorithms.thumbnails.shared.steps.fetch_source import LocalVideo
from app.algorithms.thumbnails.shared.store_take_options import StoreTakeOptions
from app.config import CONTENT_DIR
from app.dependencies import generate_structured
from app.lib.content import ReadMarkdown
from app.lib.thumbnail import LabelImage
from app.services.costs import RecordLlmCall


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
                options = SharpestFrames().execute(video, folder / f"{variant_index}-{moment_index}", moment, duration)
                groups.append({"variant": variant_index, "text": variant["text"], "options": options})
        picks = self._ask(context, groups)
        takes = [[] for _ in thumbnail.analysis["variants"]]
        for number, group in enumerate(groups, start=1):
            pick = picks.get(number)
            option = pick.option - 1 if pick else 0
            variant_takes = takes[group["variant"]]
            prefix = f"takes/{group['variant']}-{len(variant_takes)}"
            options = StoreTakeOptions().execute(thumbnail.id, prefix, group["options"])
            variant_takes.append({"time": options[option]["time"], "frame_key": options[option]["frame_key"],
                                  "reason": pick.reason if pick else "", "option": option, "options": options})
        thumbnail.analysis = {**thumbnail.analysis, "takes": takes}
        return f"{len(groups)} quadro(s) escolhido(s)"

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
