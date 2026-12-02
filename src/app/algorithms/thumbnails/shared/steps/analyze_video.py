from pydantic import BaseModel

from app.algorithms.base import StepFailed
from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailStep
from app.algorithms.thumbnails.shared.brief_video import BriefVideo, fit_moments, moments_needed
from app.config import CONTENT_DIR
from app.dependencies import generate_structured
from app.lib.content import ReadMarkdown
from app.services.catalog import GetThumbnailStyle
from app.services.costs import RecordLlmCall

VARIANTS = 3


class VariantPlan(BaseModel):
    text: str
    moments: list[float]
    reason: str
    background_query: str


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
        result = generate_structured().execute(prompt, brief.text, VideoAnalysis, images=brief.images)
        RecordLlmCall(context.session).execute(None, self.name, result.usage, thumbnail=thumbnail)
        analysis = result.value
        variants = [variant for variant in analysis.variants if variant.text.strip() and variant.moments][:VARIANTS]
        if not variants:
            raise StepFailed("o Claude não propôs nenhuma variante")
        for variant in variants:
            variant.moments = fit_moments(variant.moments, moments_needed(style.composition), duration)
        thumbnail.analysis = {**analysis.model_dump(), "variants": [variant.model_dump() for variant in variants]}
        return analysis.hook
