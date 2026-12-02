from pathlib import Path

from PIL import Image

from app.algorithms.thumbnails.shared.files import store_image, thumbnail_key

MINI_WIDTH = 480


class StoreTakeOptions:
    def execute(self, thumbnail_id: int, prefix: str, options: list[tuple[float, Path]]) -> list[dict]:
        stored = []
        for number, (time, frame) in enumerate(options):
            image = Image.open(frame).convert("RGB")
            frame_key = store_image(image, thumbnail_key(thumbnail_id, f"{prefix}-o{number}.jpg"))
            image.thumbnail((MINI_WIDTH, MINI_WIDTH))
            mini_key = store_image(image, thumbnail_key(thumbnail_id, f"{prefix}-o{number}-mini.jpg"))
            stored.append({"time": time, "frame_key": frame_key, "mini_key": mini_key})
        return stored
