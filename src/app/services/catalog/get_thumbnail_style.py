from app.services.catalog.entries import ThumbnailStyle
from app.services.catalog.list_thumbnail_styles import ListThumbnailStyles


class GetThumbnailStyle:
    def execute(self, style_id: str) -> ThumbnailStyle:
        style = next((item for item in ListThumbnailStyles().execute() if item.id == style_id), None)
        if style is None:
            raise LookupError(f"estilo de thumb desconhecido: {style_id}")
        return style
