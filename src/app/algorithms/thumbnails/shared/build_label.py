from app.algorithms.thumbnails.shared.look import ThumbnailLook
from app.lib.thumbnail import Box, LabelLayer


class BuildLabel:
    def execute(self, look: ThumbnailLook, text: str, box: Box, kind: str | None = None,
                align: str = "left") -> list[LabelLayer]:
        kind = kind or look.setting("label", "")
        if not text.strip() or not kind:
            return []
        words = text.upper() if look.setting("uppercase", True) else text
        if kind == "tape":
            return [LabelLayer("tape", words, look.font, box, fill=look.highlight_color, color="#000000", align=align)]
        if kind == "counter":
            return [LabelLayer("counter", words, look.font, box, fill="#0B0B0F", color=look.highlight_color, align=align)]
        if kind == "news":
            return [LabelLayer("news", words, look.font, box, fill="#FFFFFF", color="#0B0B0F",
                               tag=look.setting("news_tag", "URGENTE"), tag_fill=look.accent_color,
                               tag_color="#FFFFFF", align=align)]
        return [LabelLayer(kind, words, look.font, box, fill=look.accent_color, color=look.text_color, align=align)]
