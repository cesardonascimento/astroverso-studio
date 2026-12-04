import copy
from io import BytesIO
from typing import Literal

from PIL import Image
from pydantic import BaseModel

from app.ai.claude import ImageInput
from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailStep
from app.algorithms.thumbnails.quadros.apply_revision import ApplyRevision
from app.algorithms.thumbnails.shared.files import read_image
from app.algorithms.thumbnails.shared.save_version import SaveVersion
from app.config import CONTENT_DIR
from app.dependencies import thumbnail_generator
from app.lib.content import ReadMarkdown
from app.models import VersionKind
from app.services.catalog import GetThumbnailStyle
from app.services.costs import RecordLlmCall
from app.services.settings import studio_settings

MOBILE_SIZE = (168, 94)
FIX_BELOW = 7.0
CRITERIA = ("legibility", "focus", "contrast", "emotion", "curiosity", "honesty")


class VariantVerdict(BaseModel):
    variant: int
    legibility: int
    focus: int
    contrast: int
    emotion: int
    curiosity: int
    honesty: int
    verdict: str
    fix: str


class Judgement(BaseModel):
    verdicts: list[VariantVerdict]
    best: int


class KeepChoice(BaseModel):
    variant: int
    keep: Literal["before", "after"]
    reason: str


class Comparison(BaseModel):
    choices: list[KeepChoice]


def score(verdict: VariantVerdict) -> float:
    return round(sum(getattr(verdict, name) for name in CRITERIA) / len(CRITERIA), 1)


def jpeg(image: Image.Image) -> ImageInput:
    buffer = BytesIO()
    image.convert("RGB").save(buffer, "JPEG", quality=88)
    return ImageInput(buffer.getvalue())


class JudgeVariants(ThumbnailStep):
    name = "judge"
    label = "Juiz"

    def execute(self, context: ThumbnailContext) -> str:
        if studio_settings().thumbnail_judge == "off":
            return "juiz desligado nas Configurações"
        thumbnail = context.thumbnail
        variants = thumbnail.version.variants
        images, parts = [], [self._brief(context)]
        for number, variant in enumerate(variants, start=1):
            preview = read_image(variant["preview_key"])
            images += [jpeg(preview.resize(MOBILE_SIZE, Image.Resampling.LANCZOS)), jpeg(preview)]
            problems = [check["message"] for check in variant.get("checks", []) if not check["ok"]]
            parts.append(f"VARIANTE {number} (imagens {2 * number - 1}: no celular, {2 * number}: grande)\n"
                         f"texto: {variant.get('text') or '(sem texto)'}\nrótulo: {variant.get('label') or '(nenhum)'}\n"
                         f"alertas das checagens: {'; '.join(problems) or 'nenhum'}")
        prompt = ReadMarkdown().execute(CONTENT_DIR / "thumbnails" / "judge.md").body
        result = thumbnail_generator().execute(prompt, "\n\n".join(parts), Judgement, images=images)
        RecordLlmCall(context.session).execute(None, self.name, result.usage, thumbnail=thumbnail)
        judgement = result.value
        verdicts = {verdict.variant: verdict for verdict in judgement.verdicts if 1 <= verdict.variant <= len(variants)}
        self._store(context, judgement, verdicts)
        before = copy.deepcopy(thumbnail.version.variants)
        fixed = []
        for number, verdict in sorted(verdicts.items()):
            if verdict.fix.strip() and score(verdict) < FIX_BELOW:
                ApplyRevision(context, self.name).execute(number - 1, verdict.fix, VersionKind.REVISION,
                                                          f"correção do juiz na variante {number}",
                                                          {"judge": self._summary(verdict, corrected=True)})
                fixed.append(str(number))
        kept = self._compare(context, before, [int(number) for number in fixed]) if fixed else []
        notes = [f"v{number}: {score(verdict)}" for number, verdict in sorted(verdicts.items())]
        corrected = f" · corrigidas: {', '.join(fixed)}" if fixed else ""
        restored = f" · mantidas as originais: {', '.join(map(str, kept))}" if kept else ""
        return f"notas {', '.join(notes)} · melhor: {judgement.best}{corrected}{restored}"

    def _compare(self, context: ThumbnailContext, before: list[dict], numbers: list[int]) -> list[int]:
        thumbnail = context.thumbnail
        after = thumbnail.version.variants
        images, parts = [], [self._brief(context)]
        for position, number in enumerate(numbers):
            first = 4 * position + 1
            for variant in (before[number - 1], after[number - 1]):
                preview = read_image(variant["preview_key"])
                images += [jpeg(preview.resize(MOBILE_SIZE, Image.Resampling.LANCZOS)), jpeg(preview)]
            parts.append(f"VARIANTE {number}: antes (imagens {first} e {first + 1}) e depois da correção (imagens "
                         f"{first + 2} e {first + 3}). Pedido de correção: {after[number - 1]['judge']['fix']}")
        prompt = ReadMarkdown().execute(CONTENT_DIR / "thumbnails" / "judge_compare.md").body
        result = thumbnail_generator().execute(prompt, "\n\n".join(parts), Comparison, images=images)
        RecordLlmCall(context.session).execute(None, self.name, result.usage, thumbnail=thumbnail)
        kept = sorted({choice.variant for choice in result.value.choices
                       if choice.keep == "before" and choice.variant in numbers})
        if not kept:
            return []
        variants = copy.deepcopy(after)
        for number in kept:
            variants[number - 1] = {**before[number - 1],
                                    "judge": {**before[number - 1]["judge"], "kept_original": True}}
        SaveVersion(context.session).execute(thumbnail, variants, VersionKind.REVISION,
                                             f"o juiz manteve a original nas variantes {', '.join(map(str, kept))}",
                                             thumbnail.version.chosen)
        return kept

    def _brief(self, context: ThumbnailContext) -> str:
        thumbnail = context.thumbnail
        style = GetThumbnailStyle().execute(thumbnail.look["style"])
        analysis = thumbnail.analysis or {}
        return "\n".join([f"TÍTULO DO VÍDEO: {thumbnail.title or '(sem título)'}",
                          f"O QUE O VÍDEO É: {analysis.get('summary', '')}",
                          f"GANCHO: {analysis.get('hook', '')}",
                          f"ESTILO: {style.title}: {style.description}"])

    def _summary(self, verdict: VariantVerdict, corrected: bool = False) -> dict:
        return {"score": score(verdict), "verdict": verdict.verdict, "fix": verdict.fix, "corrected": corrected,
                **{name: getattr(verdict, name) for name in CRITERIA}}

    def _store(self, context: ThumbnailContext, judgement: Judgement, verdicts: dict[int, VariantVerdict]) -> None:
        thumbnail = context.thumbnail
        thumbnail.analysis = {**(thumbnail.analysis or {}), "judge": judgement.model_dump()}
        variants = copy.deepcopy(thumbnail.version.variants)
        for number, verdict in verdicts.items():
            variants[number - 1]["judge"] = self._summary(verdict)
        thumbnail.version.variants = variants
