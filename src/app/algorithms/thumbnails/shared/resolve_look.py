from io import BytesIO

from PIL import Image

from app.algorithms.thumbnails.shared.look import ThumbnailLook
from app.dependencies import read_object
from app.services.catalog import GetThumbnailFont, GetThumbnailStyle, ListThumbnailFonts


class ResolveLook:
    def execute(self, identity: dict) -> ThumbnailLook:
        style = GetThumbnailStyle().execute(identity["style"])
        return ThumbnailLook(style=style, font=self._font(identity.get("font") or style.font),
                             text_color=identity.get("text_color") or style.text_color,
                             highlight_color=identity.get("highlight_color") or style.highlight_color,
                             accent_color=identity.get("accent_color") or style.accent_color,
                             outline_color=str(style.layout.get("outline_color", "#000000")),
                             logo_position=identity.get("logo_position", "inferior-direito"),
                             notes=identity.get("notes", ""), logo=self._image(identity.get("logo_key")),
                             reference=self._image(identity.get("reference_key")),
                             reference_person=self._image(identity.get("reference_cutout_key")))

    def _font(self, name: str):
        try:
            return GetThumbnailFont().execute(name).path
        except LookupError:
            return ListThumbnailFonts().execute()[0].path

    def _image(self, key: str | None) -> Image.Image | None:
        if not key:
            return None
        data = b"".join(read_object().execute(key).chunks)
        image = Image.open(BytesIO(data))
        image.load()
        return image
