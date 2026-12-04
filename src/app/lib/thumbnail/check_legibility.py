from dataclasses import dataclass

from PIL import Image, ImageFilter, ImageOps, ImageStat

from app.lib.thumbnail.compose_thumbnail import ComposeThumbnail
from app.lib.thumbnail.fit_text import FitText
from app.lib.thumbnail.layers import Canvas, FinishLayer, GradientLayer, PictureLayer, TextLayer

MOBILE_WIDTH = 168
MIN_MOBILE_TEXT_PX = 9
MIN_CONTRAST = 3.0
MAX_TEXT_AREA = 0.45
MIN_PERSON_AREA = 0.12
MAX_CLUTTER = 30.0
CLUTTER_WIDTH = 320


@dataclass(frozen=True)
class LegibilityCheck:
    name: str
    ok: bool
    value: float
    message: str


def luminance(color: tuple[int, ...]) -> float:
    channels = [value / 255 for value in color[:3]]
    linear = [value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4 for value in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(first: tuple[int, ...], second: tuple[int, ...]) -> float:
    light, dark = sorted((luminance(first), luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


class CheckLegibility:
    def execute(self, canvas: Canvas, layers: list) -> list[LegibilityCheck]:
        backdrop = ComposeThumbnail().execute(canvas, [layer for layer in layers
                                                       if isinstance(layer, (PictureLayer, GradientLayer, FinishLayer))])
        texts = [layer for layer in layers if isinstance(layer, TextLayer) and layer.words]
        checks = [self._clutter(backdrop)]
        people = [layer for layer in layers if isinstance(layer, PictureLayer) and layer.role == "person"]
        if people:
            checks.append(self._person(canvas, people))
        if texts:
            checks += [self._size(canvas, texts), self._contrast(backdrop, texts), self._area(canvas, texts)]
        return checks

    def _pixels(self, canvas: Canvas, layer) -> tuple[int, int, int, int]:
        box = layer.box
        return (round(box.x * canvas.width), round(box.y * canvas.height), max(round(box.width * canvas.width), 1),
                max(round(box.height * canvas.height), 1))

    def _size(self, canvas: Canvas, texts: list[TextLayer]) -> LegibilityCheck:
        smallest = min(self._font_size(canvas, layer) for layer in texts) * MOBILE_WIDTH / canvas.width
        return LegibilityCheck("tamanho do texto", smallest >= MIN_MOBILE_TEXT_PX, round(smallest, 1),
                               f"a letra fica com {smallest:.0f} px no celular (mínimo {MIN_MOBILE_TEXT_PX})")

    def _font_size(self, canvas: Canvas, layer: TextLayer) -> int:
        _, _, width, height = self._pixels(canvas, layer)
        return FitText().execute(layer.words, layer.font, width, height, layer.max_lines, layer.line_spacing).font.size

    def _contrast(self, backdrop: Image.Image, texts: list[TextLayer]) -> LegibilityCheck:
        canvas = Canvas(backdrop.width, backdrop.height)
        worst = None
        for layer in texts:
            left, top, width, height = self._pixels(canvas, layer)
            region = backdrop.crop((left, top, left + width, top + height))
            middle = tuple(round(value) for value in ImageStat.Stat(region).median)
            text = Image.new("RGB", (1, 1), layer.color).getpixel((0, 0))
            outline = Image.new("RGB", (1, 1), layer.outline_color).getpixel((0, 0))
            ratio = contrast(text, middle)
            if layer.outline >= 0.05:
                ratio = max(ratio, min(contrast(text, outline), max(contrast(outline, middle), MIN_CONTRAST)))
            worst = ratio if worst is None else min(worst, ratio)
        return LegibilityCheck("contraste do texto", worst >= MIN_CONTRAST, round(worst, 2),
                               f"contraste {worst:.1f}:1 entre o texto e o fundo (mínimo {MIN_CONTRAST:.0f}:1)")

    def _area(self, canvas: Canvas, texts: list[TextLayer]) -> LegibilityCheck:
        covered = 0.0
        for layer in texts:
            _, _, width, height = self._pixels(canvas, layer)
            fitted = FitText().execute(layer.words, layer.font, width, height, layer.max_lines, layer.line_spacing)
            space = fitted.font.getlength(" ")
            widest = max(sum(fitted.font.getlength(layer.words[index]) for index in line) + space * (len(line) - 1)
                         for line in fitted.lines)
            covered += widest * fitted.line_height * len(fitted.lines)
        area = min(covered / (canvas.width * canvas.height), 1)
        return LegibilityCheck("área do texto", area <= MAX_TEXT_AREA, round(area, 2),
                               f"o texto ocupa até {area:.0%} da imagem (máximo {MAX_TEXT_AREA:.0%})")

    def _person(self, canvas: Canvas, people: list[PictureLayer]) -> LegibilityCheck:
        largest = 0.0
        for layer in people:
            _, _, width, height = self._pixels(canvas, layer)
            placed = ImageOps.contain(layer.image.convert("RGBA"), (width, height)) if layer.fit == "contain" \
                else ImageOps.fit(layer.image.convert("RGBA"), (width, height))
            alpha = placed.getchannel("A").histogram()
            largest = max(largest, sum(alpha[128:]) / (canvas.width * canvas.height))
        return LegibilityCheck("tamanho da pessoa", largest >= MIN_PERSON_AREA, round(largest, 2),
                               f"a pessoa ocupa {largest:.0%} da imagem (mínimo {MIN_PERSON_AREA:.0%})")

    def _clutter(self, backdrop: Image.Image) -> LegibilityCheck:
        gray = backdrop.convert("L")
        gray = gray.resize((CLUTTER_WIDTH, round(gray.height * CLUTTER_WIDTH / gray.width)))
        edges = ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES)).mean[0]
        return LegibilityCheck("fundo limpo", edges <= MAX_CLUTTER, round(edges, 1),
                               f"bordas no fundo: {edges:.0f} (acima de {MAX_CLUTTER:.0f}, a imagem fica poluída)")
