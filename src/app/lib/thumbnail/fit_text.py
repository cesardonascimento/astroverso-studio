from dataclasses import dataclass
from pathlib import Path

from PIL import ImageFont


@dataclass
class FittedText:
    font: ImageFont.FreeTypeFont
    lines: list[list[int]]
    line_height: int


class FitText:
    def execute(self, words: list[str], font_path: Path, width: int, height: int, max_lines: int,
                line_spacing: float = 1.0) -> FittedText:
        low, high = 8, max(height, 8)
        best = self._layout(words, font_path, low, width, line_spacing)
        while low <= high:
            size = (low + high) // 2
            fitted = self._layout(words, font_path, size, width, line_spacing)
            if fitted and len(fitted.lines) <= max_lines and fitted.line_height * len(fitted.lines) <= height:
                best, low = fitted, size + 1
            else:
                high = size - 1
        return best

    def _layout(self, words: list[str], font_path: Path, size: int, width: int,
                line_spacing: float) -> FittedText | None:
        font = ImageFont.truetype(str(font_path), size)
        space = font.getlength(" ")
        lines: list[list[int]] = []
        current: list[int] = []
        used = 0.0
        for index, word in enumerate(words):
            length = font.getlength(word)
            if length > width:
                return None
            if current and used + space + length > width:
                lines.append(current)
                current, used = [], 0.0
            used += (space if current else 0) + length
            current.append(index)
        if current:
            lines.append(current)
        ascent, descent = font.getmetrics()
        return FittedText(font=font, lines=lines, line_height=int((ascent + descent) * line_spacing))
