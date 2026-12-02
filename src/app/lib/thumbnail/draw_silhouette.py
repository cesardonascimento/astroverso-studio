from PIL import Image, ImageDraw


class DrawSilhouette:
    def execute(self, width: int, height: int, color: str) -> Image.Image:
        image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        head = width * 0.3
        draw.ellipse((width / 2 - head, height * 0.05, width / 2 + head, height * 0.05 + head * 2.4), fill=color)
        draw.rounded_rectangle((width * 0.05, height * 0.62, width * 0.95, height * 1.2), radius=width * 0.35,
                               fill=color)
        draw.rectangle((width * 0.38, height * 0.5, width * 0.62, height * 0.7), fill=color)
        return image
