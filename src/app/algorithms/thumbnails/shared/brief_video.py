from dataclasses import dataclass
from io import BytesIO

from app.ai.claude import ImageInput
from app.algorithms.thumbnails.base import ThumbnailContext
from app.algorithms.thumbnails.shared.files import read_image, thumbnail_dir
from app.algorithms.thumbnails.shared.steps.fetch_source import LocalVideo
from app.algorithms.thumbnails.shared.steps.transcribe_video import load_transcript
from app.lib.ffmpeg import BuildContactSheets
from app.lib.media import Word
from app.services.catalog import ThumbnailStyle

TILES_PER_SHEET = 12
MIN_TILES, MAX_TILES = 24, 96
SECONDS_PER_TILE = 15
LINE_SECONDS = 20
MAX_TRANSCRIPT_CHARS = 120_000
MOMENTS_PER_COMPOSITION = {"antes-depois": 2, "confronto": 2}
TEXT_MODES = {
    "required": "obrigatório nas 3 variantes",
    "optional": "opcional: pelo menos uma das 3 variantes fica sem texto (text vazio), apoiada só na imagem e no "
                "rótulo; nas outras, siga o limite de palavras",
    "none": "nenhum: deixe text vazio nas 3 variantes; só o rótulo, se o estilo pedir",
}
LABEL_KINDS = {
    "badge": "um selo curto (prova social ou destaque, ex.: \"70 MI DE VIEWS\", \"NOVO\")",
    "tape": "um rótulo em fita com o nome do objeto, lugar ou assunto (ex.: \"IRÃ\", \"PERCARBONATO\")",
    "counter": "um contador ou marcador de progresso (ex.: \"DIA 30\", \"R$ 1.000\", \"#967\")",
    "news": "a manchete de uma faixa de telejornal, de 2 a 5 palavras (ex.: \"JUROS SOBEM DE NOVO\")",
}


@dataclass
class VideoBrief:
    text: str
    images: list[ImageInput]


def text_mode(style: ThumbnailStyle) -> str:
    mode = str(style.layout.get("text", "required"))
    return mode if mode in TEXT_MODES else "required"


def label_rule(style: ThumbnailStyle) -> str:
    kind = style.layout.get("label")
    if kind not in LABEL_KINDS:
        return "nenhum: deixe label vazio"
    return f"{LABEL_KINDS[kind]}, no idioma do vídeo, até 4 palavras; vazio se nada verdadeiro couber"


def moments_needed(composition: str) -> int:
    return MOMENTS_PER_COMPOSITION.get(composition, 1)


def fit_moments(moments: list[float], needed: int, duration: float) -> list[float]:
    fitted = [min(max(moment, 0), max(duration - 0.2, 0)) for moment in moments][:needed]
    return fitted + [fitted[-1]] * (needed - len(fitted))


def image_input(key: str) -> ImageInput:
    buffer = BytesIO()
    read_image(key).convert("RGB").save(buffer, "JPEG", quality=85)
    return ImageInput(buffer.getvalue())


class BriefVideo:
    def execute(self, context: ThumbnailContext, style: ThumbnailStyle,
                extra_images: list[tuple[ImageInput, str]] | None = None) -> VideoBrief:
        thumbnail = context.thumbnail
        look = thumbnail.look
        duration = float(thumbnail.source.get("duration_s") or 0)
        sheets = BuildContactSheets().execute(LocalVideo().execute(context),
                                              thumbnail_dir(context.workspace, thumbnail.id) / "folhas",
                                              self._times(duration))
        images = [ImageInput(sheet.read_bytes()) for sheet in sheets]
        labels = []
        if look.get("reference_key"):
            images.append(image_input(look["reference_key"]))
            labels.append("a thumb de referência do canal")
        for image, label in extra_images or []:
            images.append(image)
            labels.append(label)
        parts = [f"TÍTULO DO VÍDEO: {thumbnail.title or '(sem título)'}",
                 f"DURAÇÃO: {duration / 60:.1f} min",
                 f"ESTILO: {style.title}: {style.description}",
                 f"COMPOSIÇÃO: {style.composition} ({moments_needed(style.composition)} momento(s) por variante)",
                 f"LIMITE DE PALAVRAS DO TEXTO: {style.layout.get('max_words', 4)}",
                 f"TEXTO: {TEXT_MODES[text_mode(style)]}",
                 f"RÓTULO (label): {label_rule(style)}",
                 f"RECORTE DO OBJETO (object_en): {'sim' if style.layout.get('object_cutout') else 'não, deixe vazio'}",
                 f"BUSCA NO ACERVO (background_query): {'sim' if style.layout.get('background') == 'acervo' else 'não, deixe vazio'}",
                 f"REGRAS DO ESTILO:\n{style.guidance}"]
        if look.get("notes"):
            parts.append(f"NOTAS DO CANAL:\n{look['notes']}")
        lessons = (look.get("lessons") or {}).get("items") or []
        if lessons:
            parts.append("LIÇÕES DOS TESTES A/B DO CANAL (o público dele preferiu):\n" + "\n".join(
                f"- {item['lesson']} ({item['tests']} teste(s))" for item in lessons))
        if thumbnail.instructions:
            parts.append(f"INSTRUÇÕES DESTE PEDIDO:\n{thumbnail.instructions}")
        after = f"; depois delas, {', '.join(labels)}" if labels else ""
        parts.append(f"IMAGENS: {len(sheets)} folha(s) de contato, em ordem de tempo{after}.")
        parts.append(f"TRANSCRIÇÃO:\n{self._transcript(load_transcript(context))}")
        return VideoBrief("\n\n".join(parts), images)

    def _times(self, duration: float) -> list[float]:
        tiles = round(min(max(duration / SECONDS_PER_TILE, MIN_TILES), MAX_TILES) / TILES_PER_SHEET) * TILES_PER_SHEET
        return [duration * (index + 0.5) / tiles for index in range(tiles)] if duration else [0.0]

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
