import copy

from app.algorithms.base import StepFailed
from app.algorithms.thumbnails.base import ThumbnailContext
from app.algorithms.thumbnails.quadros.build_material import BuildQuadrosMaterial
from app.algorithms.thumbnails.quadros.layout import QuadrosLayout
from app.algorithms.thumbnails.shared import CutoutPeople, ResolveLook
from app.algorithms.thumbnails.shared.cutout_take import CutoutTake
from app.algorithms.thumbnails.shared.files import item_at, thumbnail_dir
from app.algorithms.thumbnails.shared.render_variant import RenderVariant
from app.algorithms.thumbnails.shared.save_version import SaveVersion
from app.algorithms.thumbnails.shared.sharpest_frames import SharpestFrames
from app.algorithms.thumbnails.shared.steps.fetch_source import LocalVideo
from app.algorithms.thumbnails.shared.store_take_options import StoreTakeOptions
from app.dependencies import remove_background


class RebuildVariant:
    def __init__(self, context: ThumbnailContext):
        self.context = context

    def execute(self, index: int, text: str, changes: list[dict], kind: str, summary: str | None,
                query: str | None = None, extra: dict | None = None) -> None:
        thumbnail = self.context.thumbnail
        current = thumbnail.version
        if current is None or not 0 <= index < len(current.variants):
            raise StepFailed("a variante não existe mais")
        number = thumbnail.current_version + 1
        variants = copy.deepcopy(current.variants)
        variant = variants[index]
        cutter = None
        takes = []
        for position, take in enumerate(variant.get("takes", [])):
            change = changes[position] if position < len(changes) else {}
            updated = self._apply(take, change, f"takes/{index}-{position}-v{number}")
            if updated is not take:
                cutter = cutter or CutoutTake(CutoutPeople(remove_background()))
                updated = cutter.execute(updated)
            takes.append(updated)
        subject, bank_query = None, ""
        plan = item_at(thumbnail.analysis.get("variants") or [], index) or {}
        if query is None:
            query = plan.get("background_query", "")
            subject = item_at(thumbnail.analysis.get("subjects") or [], index)
            bank_query = plan.get("bank_query", "")
        backgrounds = thumbnail.analysis.get("backgrounds") or []
        fallback = backgrounds[index] if index < len(backgrounds) else None
        label = (extra or {}).get("label", variant.get("label", ""))
        object_query = (extra or {}).get("object_en", variant.get("object_en", ""))
        image_prompt = (extra or {}).get("image_prompt", variant.get("image_prompt", ""))
        material, background = BuildQuadrosMaterial(self.context).execute(index, text, takes, query, fallback, label,
                                                                          object_query, image_prompt, subject,
                                                                          (extra or {}).get("bank_query") or bank_query,
                                                                          (extra or {}).get("scene") or plan.get("scene", ""))
        rebuilt = {**variant, **(extra or {}), "text": text, "takes": takes, "background": background}
        variants[index] = RenderVariant().execute(thumbnail, number, index, ResolveLook().execute(thumbnail.look),
                                                  QuadrosLayout(), material, rebuilt)
        SaveVersion(self.context.session).execute(thumbnail, variants, kind, summary, current.chosen)

    def _apply(self, take: dict, change: dict, prefix: str) -> dict:
        if change.get("time") is not None:
            thumbnail = self.context.thumbnail
            duration = float(thumbnail.source.get("duration_s") or 0)
            folder = thumbnail_dir(self.context.workspace, thumbnail.id) / prefix
            video = LocalVideo().execute(self.context)
            frames = SharpestFrames().execute(video, folder, float(change["time"]), duration)
            options = StoreTakeOptions().execute(thumbnail.id, prefix, frames)
            return self._choose({**take, "options": options, "reason": change.get("reason", "")}, 0)
        option = change.get("option")
        if option is None or option == take.get("option") or not 0 <= option < len(take.get("options", [])):
            return take
        return self._choose({**take, "reason": change.get("reason", "")}, option)

    def _choose(self, take: dict, option: int) -> dict:
        chosen = take["options"][option]
        return {**take, "option": option, "time": chosen["time"], "frame_key": chosen["frame_key"]}
