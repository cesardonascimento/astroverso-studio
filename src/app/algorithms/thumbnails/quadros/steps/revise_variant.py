from app.algorithms.base import StepFailed
from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailStep
from app.algorithms.thumbnails.quadros.apply_revision import ApplyRevision
from app.models import VersionKind


class ReviseVariant(ThumbnailStep):
    name = "revise"
    label = "Alteração com IA"

    def execute(self, context: ThumbnailContext) -> str:
        thumbnail, payload = context.thumbnail, context.payload
        index = int(payload["variant"]) - 1
        if thumbnail.version is None or not 0 <= index < len(thumbnail.version.variants):
            raise StepFailed("a variante não existe mais")
        plan = ApplyRevision(context, self.name).execute(index, payload["request"], VersionKind.REVISION,
                                                         payload.get("summary"))
        return f"variante {index + 1}: {plan.text}"
