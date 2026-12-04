from PIL import Image, ImageDraw, ImageFilter

from app.lib.thumbnail.fit_text import FitText
from app.lib.thumbnail.layers import LabelLayer

PADDING = 0.18
TAPE_ANGLE = -4
SHADOW = (0, 0, 0, 150)


class DrawLabel:
    def execute(self, image: Image.Image, layer: LabelLayer) -> None:
        if not layer.text.strip():
            return
        width, height = image.size
        left, top = round(layer.box.x * width), round(layer.box.y * height)
        box_width, box_height = max(round(layer.box.width * width), 1), max(round(layer.box.height * height), 1)
        painter = {"badge": self._badge, "tape": self._tape, "counter": self._counter, "news": self._news,
                   "vs": self._vs}[layer.kind]
        sticker = painter(layer, box_width, box_height)
        shadow = Image.new("RGBA", sticker.size, SHADOW)
        shadow.putalpha(sticker.getchannel("A").point(lambda value: value * 150 // 255)
                        .filter(ImageFilter.GaussianBlur(max(box_height // 14, 1))))
        offset = max(box_height // 18, 1)
        free = box_width - sticker.width
        x = left + {"left": 0, "center": free // 2, "right": free}.get(layer.align, free // 2)
        position = (x, top + (box_height - sticker.height) // 2)
        image.alpha_composite(shadow, (position[0] + offset, position[1] + offset))
        image.alpha_composite(sticker, position)

    def _words(self, layer: LabelLayer, text: str, width: int, height: int):
        return FitText().execute(text.split(), layer.font, width, height, 1)

    def _plate(self, layer: LabelLayer, text: str, width: int, height: int, fill: str, color: str,
               radius_ratio: float) -> Image.Image:
        pad = round(height * PADDING)
        fitted = self._words(layer, text, width - 2 * pad * 2, height - 2 * pad)
        font = fitted.font
        text_width = round(font.getlength(" ".join(text.split())))
        plate_width = min(text_width + 4 * pad, width)
        plate = Image.new("RGBA", (plate_width, height))
        draw = ImageDraw.Draw(plate)
        draw.rounded_rectangle((0, 0, plate_width - 1, height - 1), radius=round(height * radius_ratio), fill=fill)
        ascent, descent = font.getmetrics()
        draw.text(((plate_width - text_width) / 2, (height - ascent - descent) / 2), " ".join(text.split()),
                  font=font, fill=color)
        return plate

    def _badge(self, layer: LabelLayer, width: int, height: int) -> Image.Image:
        return self._plate(layer, layer.text, width, height, layer.fill, layer.color, 0.5)

    def _counter(self, layer: LabelLayer, width: int, height: int) -> Image.Image:
        return self._plate(layer, layer.text, width, height, layer.fill, layer.color, 0.12)

    def _tape(self, layer: LabelLayer, width: int, height: int) -> Image.Image:
        plate = self._plate(layer, layer.text, width, round(height * 0.8), layer.fill, layer.color, 0.02)
        return plate.rotate(TAPE_ANGLE, expand=True, resample=Image.Resampling.BICUBIC)

    def _vs(self, layer: LabelLayer, width: int, height: int) -> Image.Image:
        size = min(width, height)
        disc = Image.new("RGBA", (size, size))
        draw = ImageDraw.Draw(disc)
        ring = max(size // 16, 2)
        draw.ellipse((0, 0, size - 1, size - 1), fill=layer.color)
        draw.ellipse((ring, ring, size - 1 - ring, size - 1 - ring), fill=layer.fill)
        inner = round(size * 0.62)
        fitted = self._words(layer, layer.text, inner, inner)
        font = fitted.font
        text_width = font.getlength(layer.text)
        ascent, descent = font.getmetrics()
        draw.text(((size - text_width) / 2, (size - ascent - descent) / 2), layer.text, font=font, fill=layer.color)
        return disc

    def _news(self, layer: LabelLayer, width: int, height: int) -> Image.Image:
        bar = Image.new("RGBA", (width, height))
        tag_width = 0
        if layer.tag.strip():
            tag = self._plate(layer, layer.tag, width // 3, height, layer.tag_fill, layer.tag_color, 0)
            tag_width = tag.width
        main = Image.new("RGBA", (width - tag_width, height), layer.fill)
        pad = round(height * PADDING)
        fitted = self._words(layer, layer.text, main.width - 2 * pad, height - 2 * pad)
        ascent, descent = fitted.font.getmetrics()
        ImageDraw.Draw(main).text((pad, (height - ascent - descent) / 2), " ".join(layer.text.split()),
                                  font=fitted.font, fill=layer.color)
        bar.alpha_composite(main, (tag_width, 0))
        if tag_width:
            bar.alpha_composite(tag, (0, 0))
        return bar
