from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailStep
from app.algorithms.thumbnails.quadros.rebuild_variant import RebuildVariant
from app.models import VersionKind

EDIT_REASON = "escolhido na edição"


class EditVariant(ThumbnailStep):
    name = "edit"
    label = "Edição"

    def execute(self, context: ThumbnailContext) -> str:
        payload = context.payload
        index = int(payload["variant"]) - 1
        changes = [{**change, "reason": EDIT_REASON} if change else {} for change in payload.get("takes") or []]
        text = payload.get("text") or context.thumbnail.version.variants[index]["text"]
        RebuildVariant(context).execute(index, text, changes, VersionKind.EDIT, payload.get("summary"))
        return f"variante {index + 1} editada"
