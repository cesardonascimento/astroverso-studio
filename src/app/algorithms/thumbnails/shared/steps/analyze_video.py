from pydantic import BaseModel

from app.algorithms.base import StepFailed
from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailStep
from app.algorithms.thumbnails.shared.brief_video import BriefVideo, fit_moments, moments_needed, text_mode
from app.config import CONTENT_DIR
from app.dependencies import thumbnail_generator
from app.lib.content import ReadMarkdown
from app.services.catalog import GetThumbnailStyle
from app.services.costs import RecordLlmCall

VARIANTS = 3


class VariantPlan(BaseModel):
    text: str
    moments: list[float]
    reason: str
    background_query: str
    label: str = ""
    scene: str = ""
    object_en: str = ""
    image_prompt: str = ""
    object_moment: float | None = None
    bank_query: str = ""


class VideoAnalysis(BaseModel):
    summary: str
    sentiment: str
    hook: str
    variants: list[VariantPlan]


class AnalyzeVideo(ThumbnailStep):
    name = "analyze"
    label = "Análise"

    def execute(self, context: ThumbnailContext) -> str:
        thumbnail = context.thumbnail
        style = GetThumbnailStyle().execute(thumbnail.look["style"])
        duration = float(thumbnail.source.get("duration_s") or 0)
        brief = BriefVideo().execute(context, style)
        prompt = ReadMarkdown().execute(CONTENT_DIR / "thumbnails" / "analyze.md").body
        result = thumbnail_generator().execute(prompt, brief.text, VideoAnalysis, images=brief.images)
        RecordLlmCall(context.session).execute(None, self.name, result.usage, thumbnail=thumbnail)
        analysis = result.value
        needs_text = text_mode(style) == "required"
        variants = [variant for variant in analysis.variants
                    if variant.moments and (variant.text.strip() or not needs_text)][:VARIANTS]
        if not variants:
            raise StepFailed("o Claude não propôs nenhuma variante")
        for variant in variants:
            variant.object_en = variant.object_en if style.layout.get("object_cutout") else ""
            variant.moments = fit_moments(variant.moments, moments_needed(style.composition), duration)
            if variant.object_moment is not None:
                variant.object_moment = fit_moments([variant.object_moment], 1, duration)[0]
        thumbnail.analysis = {**analysis.model_dump(), "variants": [variant.model_dump() for variant in variants]}
        return analysis.hook
