import re

from app.algorithms.thumbnails.shared.look import ThumbnailLook
from app.lib.thumbnail import Box, TextLayer

STARRED = re.compile(r"^\*(.+)\*([!?.,:;…]*)$")


class BuildHeadline:
    def execute(self, look: ThumbnailLook, text: str, box: Box, align: str = "left", vertical: str = "center",
                max_lines: int = 3) -> TextLayer:
        words, highlighted = [], set()
        for index, raw in enumerate(text.split()):
            starred = STARRED.match(raw)
            if starred:
                highlighted.add(index)
            word = starred.group(1) + starred.group(2) if starred else raw.strip("*")
            words.append(word.upper() if look.setting("uppercase", True) else word)
        return TextLayer(words=words, font=look.font, box=box, color=look.text_color,
                         highlight_color=look.highlight_color, highlighted=highlighted,
                         outline_color=look.outline_color, align=align, vertical=vertical, max_lines=max_lines)
