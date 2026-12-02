from PIL import Image, ImageFilter, ImageStat

SAMPLE_WIDTH = 640


class MeasureSharpness:
    def execute(self, image: Image.Image) -> float:
        gray = image.convert("L")
        if gray.width > SAMPLE_WIDTH:
            gray = gray.resize((SAMPLE_WIDTH, round(gray.height * SAMPLE_WIDTH / gray.width)))
        return ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES)).var[0]
