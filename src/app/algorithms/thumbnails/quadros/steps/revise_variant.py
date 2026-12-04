from app.algorithms.base import StepFailed
from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailStep
from app.algorithms.thumbnails.quadros.rebuild_variant import RebuildVariant
from app.algorithms.thumbnails.shared.brief_video import fit_moments
from app.algorithms.thumbnails.shared.plan_revision import PlanRevision
from app.models import VersionKind
from app.services.catalog import GetThumbnailStyle

SAME_MOMENT_SECONDS = 0.6


class ReviseVariant(ThumbnailStep):
    name = "revise"
    label = "Alteração com IA"

    def execute(self, context: ThumbnailContext) -> str:
        thumbnail, payload = context.thumbnail, context.payload
        index = int(payload["variant"]) - 1
        if thumbnail.version is None or not 0 <= index < len(thumbnail.version.variants):
            raise StepFailed("a variante não existe mais")
        variant = thumbnail.version.variants[index]
        style = GetThumbnailStyle().execute(thumbnail.look["style"])
        plan = PlanRevision(context, self.name).execute(style, variant, payload["request"])
        takes = variant.get("takes", [])
        moments = fit_moments(plan.moments, len(takes), float(thumbnail.source.get("duration_s") or 0))
        changes = [{} if abs(moment - take["time"]) < SAME_MOMENT_SECONDS else {"time": moment, "reason": plan.reason}
                   for moment, take in zip(moments, takes)]
        RebuildVariant(context).execute(index, plan.text, changes, VersionKind.REVISION, payload.get("summary"),
                                        plan.background_query, {"reason": plan.reason, "label": plan.label,
                                                                       "object_en": plan.object_en})
        return f"variante {index + 1}: {plan.text}"
