from app.algorithms.base import StepFailed
from app.algorithms.thumbnails.base import ThumbnailContext
from app.algorithms.thumbnails.shared.brief_video import BriefVideo, image_input, text_mode
from app.algorithms.thumbnails.shared.steps.analyze_video import VariantPlan
from app.config import CONTENT_DIR
from app.dependencies import thumbnail_generator
from app.lib.content import ReadMarkdown
from app.services.catalog import ThumbnailStyle
from app.services.costs import RecordLlmCall


class PlanRevision:
    def __init__(self, context: ThumbnailContext, step: str):
        self.context = context
        self.step = step

    def execute(self, style: ThumbnailStyle, variant: dict, request: str) -> VariantPlan:
        thumbnail = self.context.thumbnail
        brief = BriefVideo().execute(self.context, style, [(image_input(variant["image_key"]), "a variante atual")])
        analysis = thumbnail.analysis or {}
        moments = ", ".join(f"{take['time']:.1f} s" for take in variant.get("takes", []))
        parts = [brief.text,
                 f"O QUE O VÍDEO É: {analysis.get('summary', '')}\nSENTIMENTO: {analysis.get('sentiment', '')}\n"
                 f"GANCHO: {analysis.get('hook', '')}",
                 f"VARIANTE ATUAL:\ntexto: {variant['text'] or '(sem texto)'}\n"
                 f"rótulo: {variant.get('label') or '(sem rótulo)'}\nmomentos: {moments}",
                 f"PEDIDO DE ALTERAÇÃO:\n{request}"]
        prompt = ReadMarkdown().execute(CONTENT_DIR / "thumbnails" / "revise.md").body
        result = thumbnail_generator().execute(prompt, "\n\n".join(parts), VariantPlan, images=brief.images)
        RecordLlmCall(self.context.session).execute(None, self.step, result.usage, thumbnail=thumbnail)
        plan = result.value
        if not plan.moments or (not plan.text.strip() and text_mode(style) == "required"):
            raise StepFailed("o Claude não devolveu o texto e os momentos da variante")
        return plan
