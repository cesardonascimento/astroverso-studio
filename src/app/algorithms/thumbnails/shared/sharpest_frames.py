from pathlib import Path

from PIL import Image

from app.lib.ffmpeg import ExtractFrames
from app.lib.thumbnail import MeasureSharpness

OFFSETS = (-1.0, -0.5, 0.0, 0.5, 1.0)
OPTIONS = 3
FULL_WIDTH = 3840


class SharpestFrames:
    def execute(self, video: Path, folder: Path, moment: float, duration: float) -> list[tuple[float, Path]]:
        times = sorted({round(min(max(moment + offset, 0), max(duration - 0.2, 0)), 2) for offset in OFFSETS})
        options = list(zip(times, ExtractFrames().execute(video, folder, times, FULL_WIDTH)))
        ranked = sorted(options, key=lambda option: MeasureSharpness().execute(Image.open(option[1])), reverse=True)
        return ranked[:OPTIONS]
