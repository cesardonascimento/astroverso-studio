from dataclasses import dataclass, field
from typing import BinaryIO

LOGO_POSITIONS = {
    "inferior-direito": "Canto inferior direito",
    "inferior-esquerdo": "Canto inferior esquerdo",
    "superior-direito": "Canto superior direito",
    "superior-esquerdo": "Canto superior esquerdo",
}
IMAGE_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024
CHANNEL_IMAGES = ("logo", "reference")


class InvalidChannelStyle(ValueError):
    pass


@dataclass
class ImageUpload:
    file: BinaryIO
    content_type: str


@dataclass
class ChannelStyleForm:
    style: str = ""
    font: str = ""
    text_color: str = ""
    highlight_color: str = ""
    accent_color: str = ""
    logo_position: str = "inferior-direito"
    notes: str = ""
    images: dict[str, ImageUpload] = field(default_factory=dict)
    removed: list[str] = field(default_factory=list)
    faces_folder: str = ""


def image_extension(image: ImageUpload) -> str:
    extension = IMAGE_TYPES.get(image.content_type)
    if extension is None:
        raise InvalidChannelStyle("a imagem precisa ser PNG, JPG ou WebP")
    image.file.seek(0, 2)
    size = image.file.tell()
    image.file.seek(0)
    if size > MAX_IMAGE_BYTES:
        raise InvalidChannelStyle("a imagem passa de 10 MB")
    return extension


def channel_image_key(account_id: int, kind: str, extension: str) -> str:
    return f"thumbnails/channels/{account_id}/{kind}.{extension}"


CUTOUT_REFERENCE_STEP = "cutout_reference"
CUTOUT_REFERENCE_TOOL = "cutout"


class CutoutState:
    PENDING = "pending"
    DONE = "done"
    NO_PERSON = "no_person"
    FAILED = "failed"


SUGGEST_STYLE_STEP = "suggest_thumbnail_style"
LEARN_AB_STEP = "learn_thumbnail_ab"
LESSONS_KEY = "lessons"
SUGGESTION_KEY = "suggestion"


class SuggestionState:
    PENDING = "pending"
    DONE = "done"
    FAILED = "failed"
