from app.config import CONTENT_DIR
from app.lib.content import ListMarkdown
from app.services.catalog.entries import ThumbnailStyle

DESCRIBED_KEYS = {"title", "description", "algorithms", "font", "composition", "evidence", "text_color", "highlight_color",
                  "accent_color"}


class ListThumbnailStyles:
    def execute(self) -> list[ThumbnailStyle]:
        return [self._style(document) for document in
                ListMarkdown().execute(CONTENT_DIR / "thumbnails" / "styles")]

    def _style(self, document) -> ThumbnailStyle:
        meta = document.meta
        return ThumbnailStyle(id=document.path.stem, title=str(meta.get("title", document.path.stem)),
                              description=str(meta.get("description", "")),
                              algorithms=[str(item) for item in meta.get("algorithms", ["quadros"])],
                              font=str(meta.get("font", "")),
                              composition=str(meta.get("composition", document.path.stem)),
                              evidence=str(meta.get("evidence", "inferido")),
                              text_color=str(meta.get("text_color", "#FFFFFF")),
                              highlight_color=str(meta.get("highlight_color", "#FFE500")),
                              accent_color=str(meta.get("accent_color", "#E62117")),
                              layout={key: value for key, value in meta.items() if key not in DESCRIBED_KEYS},
                              guidance=document.body)
