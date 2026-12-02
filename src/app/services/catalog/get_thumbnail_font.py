from app.services.catalog.entries import ThumbnailFont
from app.services.catalog.list_thumbnail_fonts import ListThumbnailFonts


class GetThumbnailFont:
    def execute(self, name: str) -> ThumbnailFont:
        fonts = ListThumbnailFonts().execute()
        font = next((item for item in fonts if item.name == name), None)
        if font is None:
            raise LookupError(f"fonte desconhecida: {name}")
        return font
