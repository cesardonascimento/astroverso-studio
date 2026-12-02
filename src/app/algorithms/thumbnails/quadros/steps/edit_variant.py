import copy

from app.algorithms.base import StepFailed
from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailStep
from app.algorithms.thumbnails.quadros.build_material import BuildQuadrosMaterial
from app.algorithms.thumbnails.quadros.layout import QuadrosLayout
from app.algorithms.thumbnails.shared import CutoutPeople, ResolveLook
from app.algorithms.thumbnails.shared.cutout_take import CutoutTake
from app.algorithms.thumbnails.shared.files import thumbnail_dir
from app.algorithms.thumbnails.shared.render_variant import RenderVariant
from app.algorithms.thumbnails.shared.save_version import SaveVersion
from app.algorithms.thumbnails.shared.sharpest_frames import SharpestFrames
from app.algorithms.thumbnails.shared.steps.fetch_source import LocalVideo
from app.algorithms.thumbnails.shared.store_take_options import StoreTakeOptions
from app.dependencies import remove_background
from app.models import VersionKind


class EditVariant(ThumbnailStep):
    name = "edit"
    label = "Edição"

    def execute(self, context: ThumbnailContext) -> str:
        thumbnail, payload = context.thumbnail, context.payload
        current = thumbnail.version
        index = int(payload["variant"]) - 1
        if current is None or not 0 <= index < len(current.variants):
            raise StepFailed("a variante a editar não existe mais")
        number = thumbnail.current_version + 1
        variants = copy.deepcopy(current.variants)
        variant = variants[index]
        changes = payload.get("takes") or []
        cutter = None
        takes = []
        for position, take in enumerate(variant.get("takes", [])):
            change = changes[position] if position < len(changes) else {}
            updated = self._apply(context, take, change, f"takes/{index}-{position}-v{number}")
            if updated is not take:
                cutter = cutter or CutoutTake(CutoutPeople(remove_background()))
                updated = cutter.execute(updated)
            takes.append(updated)
        text = payload.get("text") or variant["text"]
        plans = thumbnail.analysis.get("variants") or []
        query = plans[index].get("background_query", "") if index < len(plans) else ""
        material, background = BuildQuadrosMaterial(context).execute(index, text, takes, query)
        edited = {**variant, "text": text, "takes": takes, "background": background}
        variants[index] = RenderVariant().execute(thumbnail, number, index, ResolveLook().execute(thumbnail.look),
                                                  QuadrosLayout(), material, edited)
        SaveVersion(context.session).execute(thumbnail, variants, VersionKind.EDIT, payload.get("summary"),
                                             current.chosen)
        return f"variante {index + 1} editada"

    def _apply(self, context: ThumbnailContext, take: dict, change: dict, prefix: str) -> dict:
        if change.get("time") is not None:
            thumbnail = context.thumbnail
            duration = float(thumbnail.source.get("duration_s") or 0)
            folder = thumbnail_dir(context.workspace, thumbnail.id) / prefix
            frames = SharpestFrames().execute(LocalVideo().execute(context), folder, float(change["time"]), duration)
            options = StoreTakeOptions().execute(thumbnail.id, prefix, frames)
            return self._choose({**take, "options": options, "reason": "momento escolhido na edição"}, 0)
        option = change.get("option")
        if option is None or option == take.get("option") or not 0 <= option < len(take.get("options", [])):
            return take
        return self._choose({**take, "reason": "quadro escolhido na edição"}, option)

    def _choose(self, take: dict, option: int) -> dict:
        chosen = take["options"][option]
        return {**take, "option": option, "time": chosen["time"], "frame_key": chosen["frame_key"]}
