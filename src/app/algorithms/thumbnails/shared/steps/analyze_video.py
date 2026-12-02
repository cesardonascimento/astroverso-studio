from io import BytesIO

from pydantic import BaseModel

from app.ai.claude import ImageInput
from app.algorithms.base import StepFailed
from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailStep
from app.algorithms.thumbnails.shared.files import read_image, thumbnail_dir
from app.algorithms.thumbnails.shared.steps.fetch_source import LocalVideo
from app.algorithms.thumbnails.shared.steps.transcribe_video import load_transcript
from app.config import CONTENT_DIR
from app.dependencies import generate_structured
from app.lib.content import ReadMarkdown
from app.lib.ffmpeg import BuildContactSheets
from app.lib.media import Word
from app.services.catalog import GetThumbnailStyle, ThumbnailStyle
from app.services.costs import RecordLlmCall

VARIANTS = 3
TILES_PER_SHEET = 12
MIN_TILES, MAX_TILES = 24, 96
SECONDS_PER_TILE = 15
LINE_SECONDS = 20
MAX_TRANSCRIPT_CHARS = 120_000
MOMENTS_PER_COMPOSITION = {"antes-depois": 2}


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


def moments_needed(composition: str) -> int:
    return MOMENTS_PER_COMPOSITION.get(composition, 1)


class AnalyzeVideo(ThumbnailStep):
    name = "analyze"
    label = "Análise"

    def execute(self, context: ThumbnailContext) -> str:
        thumbnail = context.thumbnail
        style = GetThumbnailStyle().execute(thumbnail.look["style"])
        duration = float(thumbnail.source.get("duration_s") or 0)
        sheets = BuildContactSheets().execute(LocalVideo().execute(context),
                                              thumbnail_dir(context.workspace, thumbnail.id) / "folhas",
                                              self._times(duration))
        images = [ImageInput(sheet.read_bytes()) for sheet in sheets]
        if thumbnail.look.get("reference_key"):
            images.append(self._reference(thumbnail.look["reference_key"]))
        prompt = ReadMarkdown().execute(CONTENT_DIR / "thumbnails" / "analyze.md").body
        result = generate_structured().execute(prompt, self._user(context, style, duration, len(sheets)),
                                               VideoAnalysis, images=images)
        RecordLlmCall(context.session).execute(None, self.name, result.usage, thumbnail=thumbnail)
        analysis = result.value
        needed = moments_needed(style.composition)
        variants = [variant for variant in analysis.variants if variant.text.strip() and variant.moments][:VARIANTS]
        if not variants:
            raise StepFailed("o Claude não propôs nenhuma variante")
        for variant in variants:
            variant.moments = [min(max(moment, 0), max(duration - 0.2, 0)) for moment in variant.moments][:needed]
            variant.moments += [variant.moments[-1]] * (needed - len(variant.moments))
        thumbnail.analysis = {**analysis.model_dump(), "variants": [variant.model_dump() for variant in variants]}
        return analysis.hook

    def _times(self, duration: float) -> list[float]:
        tiles = round(min(max(duration / SECONDS_PER_TILE, MIN_TILES), MAX_TILES) / TILES_PER_SHEET) * TILES_PER_SHEET
        return [duration * (index + 0.5) / tiles for index in range(tiles)] if duration else [0.0]

    def _reference(self, key: str) -> ImageInput:
        buffer = BytesIO()
        read_image(key).convert("RGB").save(buffer, "JPEG", quality=85)
        return ImageInput(buffer.getvalue())

    def _user(self, context: ThumbnailContext, style: ThumbnailStyle, duration: float, sheets: int) -> str:
        thumbnail = context.thumbnail
        look = thumbnail.look
        parts = [f"TÍTULO DO VÍDEO: {thumbnail.title or '(sem título)'}",
                 f"DURAÇÃO: {duration / 60:.1f} min",
                 f"ESTILO: {style.title}: {style.description}",
                 f"COMPOSIÇÃO: {style.composition} ({moments_needed(style.composition)} momento(s) por variante)",
                 f"LIMITE DE PALAVRAS DO TEXTO: {style.layout.get('max_words', 4)}",
                 f"REGRAS DO ESTILO:\n{style.guidance}"]
        if look.get("notes"):
            parts.append(f"NOTAS DO CANAL:\n{look['notes']}")
        if thumbnail.instructions:
            parts.append(f"INSTRUÇÕES DESTE PEDIDO:\n{thumbnail.instructions}")
        reference = " A última imagem é a thumb de referência do canal." if look.get("reference_key") else ""
        parts.append(f"IMAGENS: {sheets} folha(s) de contato, em ordem de tempo.{reference}")
        parts.append(f"TRANSCRIÇÃO:\n{self._transcript(load_transcript(context))}")
        return "\n\n".join(parts)

    def _transcript(self, words: list[Word]) -> str:
        if not words:
            return "(o vídeo não tem fala)"
        lines, current, start = [], [], words[0].start
        for word in words:
            if word.start - start >= LINE_SECONDS and current:
                lines.append(self._line(start, current))
                current, start = [], word.start
            current.append(word.text)
        lines.append(self._line(start, current))
        return "\n".join(lines)[:MAX_TRANSCRIPT_CHARS]

    def _line(self, start: float, words: list[str]) -> str:
        minutes, seconds = divmod(int(start), 60)
        return f"[{minutes}:{seconds:02d}] {' '.join(words)}"
