from io import BytesIO
from pathlib import Path

from PIL import Image
from pydantic import BaseModel

from app.ai.claude import ImageInput
from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailStep
from app.algorithms.thumbnails.shared.files import store_image, thumbnail_dir, thumbnail_key
from app.algorithms.thumbnails.shared.sharpest_frames import SharpestFrames
from app.algorithms.thumbnails.shared.steps.fetch_source import LocalVideo
from app.algorithms.thumbnails.shared.store_take_options import StoreTakeOptions
from app.services.acervo.list_faces import ListFaces
from app.config import CONTENT_DIR
from app.dependencies import thumbnail_generator
from app.lib.content import ReadMarkdown
from app.lib.ffmpeg import ExtractFrames
from app.lib.thumbnail import LabelImage
from app.services.costs import RecordLlmCall

BACKGROUND_FRACTIONS = (0.4, 0.6, 0.2, 0.8)
BACKGROUND_MIN_GAP_S = 6.0
BACKGROUND_WIDTH = 1920


class Pick(BaseModel):
    group: int
    option: int
    reason: str
    has_person: bool = True
    shows_subject: bool = True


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
        faces = ListFaces(context.session).execute(thumbnail.look.get("faces_folder", ""), folder / "rostos")
        groups = []
        for variant_index, variant in enumerate(thumbnail.analysis["variants"]):
            for moment_index, moment in enumerate(variant["moments"]):
                options = SharpestFrames().execute(video, folder / f"{variant_index}-{moment_index}", moment, duration)
                groups.append({"variant": variant_index, "text": variant["text"], "frames": len(options),
                               "options": options + [(moment, face.file) for face in faces]})
        for variant_index, variant in enumerate(thumbnail.analysis["variants"]):
            if variant.get("object_moment") is None:
                continue
            options = SharpestFrames().execute(video, folder / f"{variant_index}-objeto",
                                               float(variant["object_moment"]), duration)
            groups.append({"variant": variant_index, "text": variant["text"], "frames": len(options),
                           "options": options, "scene": variant.get("scene") or variant.get("background_query", "")})
        self.faces = faces
        picks = self._ask(context, groups)
        takes = [[] for _ in thumbnail.analysis["variants"]]
        subjects = [None for _ in thumbnail.analysis["variants"]]
        for number, group in enumerate(groups, start=1):
            pick = picks.get(number)
            option = pick.option - 1 if pick else 0
            if "scene" in group:
                if pick is None or pick.shows_subject:
                    options = StoreTakeOptions().execute(thumbnail.id, f"objetos/{group['variant']}", group["options"])
                    subjects[group["variant"]] = options[option]["frame_key"]
                continue
            variant_takes = takes[group["variant"]]
            prefix = f"takes/{group['variant']}-{len(variant_takes)}"
            options = StoreTakeOptions().execute(thumbnail.id, prefix, group["options"])
            face = option - group["frames"] if option >= group["frames"] else None
            variant_takes.append({"time": options[option]["time"], "frame_key": options[option]["frame_key"],
                                  "reason": pick.reason if pick else "", "option": option, "options": options,
                                  "has_person": pick.has_person if pick else True,
                                  "face": faces[face].path if face is not None else None})
        backgrounds = [self._background(context, video, variant_takes, duration, index)
                      for index, variant_takes in enumerate(takes)]
        thumbnail.analysis = {**thumbnail.analysis, "takes": takes, "backgrounds": backgrounds,
                              "subjects": subjects}
        return f"{len(groups)} quadro(s) escolhido(s)"

    def _background(self, context: ThumbnailContext, video: Path, variant_takes: list[dict], duration: float,
                    index: int) -> str | None:
        if len(variant_takes) != 1 or duration <= 0:
            return None
        moment = variant_takes[0]["time"]
        gap = max(duration * 0.12, BACKGROUND_MIN_GAP_S)
        time = next((duration * fraction for fraction in BACKGROUND_FRACTIONS
                    if abs(duration * fraction - moment) >= gap), duration / 2)
        time = min(max(time, 0), max(duration - 0.2, 0))
        folder = thumbnail_dir(context.workspace, context.thumbnail.id) / "fundos"
        frame = ExtractFrames().execute(video, folder, [time], BACKGROUND_WIDTH)[0]
        image = Image.open(frame).convert("RGB")
        return store_image(image, thumbnail_key(context.thumbnail.id, f"fundo-video-{index}.jpg"))

    def _ask(self, context: ThumbnailContext, groups: list[dict]) -> dict[int, Pick]:
        images, lines = [], []
        for number, group in enumerate(groups, start=1):
            extra = len(group["options"]) - group["frames"]
            bank = (f"; as opções {group['frames'] + 1} a {len(group['options'])} são fotos posadas do banco de "
                    f"rostos do canal") if extra else ""
            if "scene" in group:
                lines.append(f"G{number}: OBJETO da variante com o texto \"{group['text']}\", cena: {group['scene']}; "
                             f"{len(group['options'])} opções")
            else:
                lines.append(f"G{number}: variante com o texto \"{group['text']}\", {len(group['options'])} opções{bank}")
            for option, (_, frame) in enumerate(group["options"], start=1):
                buffer = BytesIO()
                LabelImage().execute(Image.open(frame), f"G{number} O{option}").save(buffer, "JPEG", quality=85)
                images.append(ImageInput(buffer.getvalue()))
        if self.faces:
            lines.append("FICHAS DO BANCO DE ROSTOS: " + "; ".join(
                f"foto {number}: {face.description or 'sem ficha'}" for number, face in enumerate(self.faces, start=1)))
        prompt = ReadMarkdown().execute(CONTENT_DIR / "thumbnails" / "pick.md").body
        result = thumbnail_generator().execute(prompt, "GRUPOS:\n" + "\n".join(lines), Picks, images=images)
        RecordLlmCall(context.session).execute(None, self.name, result.usage, thumbnail=context.thumbnail)
        return {pick.group: pick for pick in result.value.picks
                if 1 <= pick.group <= len(groups) and 1 <= pick.option <= len(groups[pick.group - 1]["options"])}
