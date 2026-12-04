from io import BytesIO
from pathlib import Path

from PIL import Image

from app.dependencies import read_object, upload_file


def thumbnail_dir(workspace: Path, thumbnail_id: int) -> Path:
    return workspace / "thumbnails" / str(thumbnail_id)


def thumbnail_key(thumbnail_id: int, name: str) -> str:
    return f"thumbnails/{thumbnail_id}/{name}"


def read_image(key: str) -> Image.Image:
    image = Image.open(BytesIO(b"".join(read_object().execute(key).chunks)))
    image.load()
    return image


def store_image(image: Image.Image, key: str, image_format: str = "JPEG") -> str:
    buffer = BytesIO()
    image.save(buffer, image_format, **({"quality": 92} if image_format == "JPEG" else {}))
    buffer.seek(0)
    return upload_file().execute(buffer, key, "image/jpeg" if image_format == "JPEG" else "image/png")


def item_at(items: list, index: int):
    return items[index] if 0 <= index < len(items) else None
