from app.algorithms.thumbnails.base import ThumbnailContext
from app.algorithms.thumbnails.quadros.rebuild_variant import RebuildVariant
from app.algorithms.thumbnails.shared.brief_video import fit_moments
from app.algorithms.thumbnails.shared.plan_revision import PlanRevision
from app.algorithms.thumbnails.shared.steps.analyze_video import VariantPlan
from app.services.catalog import GetThumbnailStyle

SAME_MOMENT_SECONDS = 0.6


class ApplyRevision:
    def __init__(self, context: ThumbnailContext, step: str):
        self.context = context
        self.step = step

    def execute(self, index: int, request: str, kind: str, summary: str | None, extra: dict | None = None) -> VariantPlan:
        thumbnail = self.context.thumbnail
        variant = thumbnail.version.variants[index]
        style = GetThumbnailStyle().execute(thumbnail.look["style"])
        plan = PlanRevision(self.context, self.step).execute(style, variant, request)
        takes = variant.get("takes", [])
        moments = fit_moments(plan.moments, len(takes), float(thumbnail.source.get("duration_s") or 0))
        changes = [{} if abs(moment - take["time"]) < SAME_MOMENT_SECONDS else {"time": moment, "reason": plan.reason}
                   for moment, take in zip(moments, takes)]
        RebuildVariant(self.context).execute(index, plan.text, changes, kind, summary, plan.background_query,
                                             {"reason": plan.reason, "label": plan.label, "object_en": plan.object_en,
                                              "image_prompt": plan.image_prompt, "bank_query": plan.bank_query,
                                              "scene": plan.scene,
                                              **(extra or {})})
        return plan
