from io import BytesIO

from PIL import Image


class EncodeJpeg:
    def execute(self, image: Image.Image, max_bytes: int, quality: int = 92) -> bytes:
        while True:
            buffer = BytesIO()
            image.convert("RGB").save(buffer, "JPEG", quality=quality, optimize=True, progressive=True)
            if buffer.tell() <= max_bytes or quality <= 40:
                return buffer.getvalue()
            quality -= 8
