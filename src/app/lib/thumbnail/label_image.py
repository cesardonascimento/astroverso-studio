from PIL import Image, ImageDraw, ImageFont


class LabelImage:
    def execute(self, image: Image.Image, label: str, width: int = 512) -> Image.Image:
        resized = image.convert("RGB").resize((width, round(image.height * width / image.width)))
        draw = ImageDraw.Draw(resized)
        font = ImageFont.load_default(size=max(width // 14, 12))
        left, top, right, bottom = draw.textbbox((8, 8), label, font=font)
        draw.rectangle((left - 6, top - 6, right + 6, bottom + 6), fill="#000000")
        draw.text((8, 8), label, font=font, fill="#FFFFFF")
        return resized
