from PIL import Image, ImageDraw, ImageFilter, ImageOps

from app.lib.thumbnail.draw_label import DrawLabel
from app.lib.thumbnail.fit_text import FitText
from app.lib.thumbnail.layers import Box, Canvas, GradientLayer, LabelLayer, PictureLayer, ShapeLayer, TextLayer

Layer = PictureLayer | GradientLayer | TextLayer | ShapeLayer | LabelLayer


class ComposeThumbnail:
    def execute(self, canvas: Canvas, layers: list[Layer]) -> Image.Image:
        image = Image.new("RGBA", (canvas.width, canvas.height), canvas.color)
        for layer in layers:
            painter = {PictureLayer: self._picture, GradientLayer: self._gradient, TextLayer: self._text,
                       ShapeLayer: self._shape, LabelLayer: DrawLabel().execute}[type(layer)]
            painter(image, layer)
        return image.convert("RGB")

    def _pixels(self, image: Image.Image, box: Box) -> tuple[int, int, int, int]:
        width, height = image.size
        return (round(box.x * width), round(box.y * height), max(round(box.width * width), 1),
                max(round(box.height * height), 1))

    def _picture(self, image: Image.Image, layer: PictureLayer) -> None:
        left, top, width, height = self._pixels(image, layer.box)
        picture = layer.image.convert("RGBA")
        if layer.fit == "cover":
            picture = ImageOps.fit(picture, (width, height), Image.Resampling.LANCZOS)
        else:
            picture = ImageOps.contain(picture, (width, height), Image.Resampling.LANCZOS)
        if layer.blur:
            picture = picture.filter(ImageFilter.GaussianBlur(layer.blur * image.width))
        if layer.darken:
            shade = Image.new("RGBA", picture.size, (0, 0, 0, round(255 * layer.darken)))
            picture = Image.alpha_composite(picture, Image.composite(shade, Image.new("RGBA", picture.size),
                                                                     picture.getchannel("A")))
        offset_x = {"left": 0, "center": (width - picture.width) // 2, "right": width - picture.width}
        offset_y = {"top": 0, "center": (height - picture.height) // 2, "bottom": height - picture.height}
        position = (left + offset_x[layer.horizontal], top + offset_y[layer.vertical])
        if layer.outline:
            image.alpha_composite(self._outline(picture, layer.outline * image.height, layer.outline_color),
                                  position)
        image.alpha_composite(picture, position)

    def _outline(self, picture: Image.Image, thickness: float, color: str) -> Image.Image:
        alpha = picture.getchannel("A").filter(ImageFilter.GaussianBlur(thickness / 2))
        alpha = alpha.point(lambda value: 255 if value > 8 else 0)
        outline = Image.new("RGBA", picture.size, color)
        outline.putalpha(alpha)
        return outline

    def _gradient(self, image: Image.Image, layer: GradientLayer) -> None:
        left, top, width, height = self._pixels(image, layer.box)
        size = 256
        ramp = Image.linear_gradient("L").resize((size, size))
        if layer.direction == "horizontal":
            ramp = ramp.rotate(90)
        elif layer.direction == "diagonal":
            ramp = Image.blend(ramp, ramp.rotate(90), 0.5)
        start = Image.new("RGBA", (size, size), layer.start)
        end = Image.new("RGBA", (size, size), layer.end)
        image.alpha_composite(Image.composite(end, start, ramp).resize((width, height)), (left, top))

    def _text(self, image: Image.Image, layer: TextLayer) -> None:
        left, top, width, height = self._pixels(image, layer.box)
        fitted = FitText().execute(layer.words, layer.font, width, height, layer.max_lines, layer.line_spacing)
        font = fitted.font
        stroke = round(font.size * layer.outline)
        shadow = round(font.size * layer.shadow)
        block = fitted.line_height * len(fitted.lines)
        y = top + {"top": 0, "center": (height - block) // 2, "bottom": height - block}[layer.vertical]
        draw = ImageDraw.Draw(image)
        space = font.getlength(" ")
        for line in fitted.lines:
            line_width = sum(font.getlength(layer.words[index]) for index in line) + space * (len(line) - 1)
            x = left + {"left": 0, "center": (width - line_width) / 2, "right": width - line_width}[layer.align]
            for index in line:
                word = layer.words[index]
                color = layer.highlight_color if index in layer.highlighted else layer.color
                if shadow:
                    draw.text((x + shadow, y + shadow), word, font=font, fill=(0, 0, 0, 160),
                              stroke_width=stroke, stroke_fill=(0, 0, 0, 160))
                draw.text((x, y), word, font=font, fill=color, stroke_width=stroke, stroke_fill=layer.outline_color)
                x += font.getlength(word) + space
            y += fitted.line_height

    def _shape(self, image: Image.Image, layer: ShapeLayer) -> None:
        left, top, width, height = self._pixels(image, layer.box)
        thickness = max(round(layer.width * image.height), 1)
        draw = ImageDraw.Draw(image)
        if layer.kind == "circle":
            draw.ellipse((left, top, left + width, top + height), outline=layer.color, width=thickness)
        elif layer.kind == "line":
            draw.rectangle((left, top, left + width, top + height), fill=layer.color)
        elif layer.kind == "arrow":
            draw.polygon(self._arrow(left, top, width, height, layer.direction), fill=layer.color)

    def _arrow(self, left: int, top: int, width: int, height: int, direction: str) -> list[tuple[float, float]]:
        shape = [(0, 0.35), (0.55, 0.35), (0.55, 0), (1, 0.5), (0.55, 1), (0.55, 0.65), (0, 0.65)]
        turn = {"right": lambda x, y: (x, y), "left": lambda x, y: (1 - x, y),
                "down": lambda x, y: (y, x), "up": lambda x, y: (y, 1 - x)}[direction]
        return [(left + point[0] * width, top + point[1] * height) for point in (turn(x, y) for x, y in shape)]
