from pathlib import Path

from app.lib.ffmpeg.run_command import run_command


class ExtractAudio:
    def execute(self, source: Path, destination: Path, max_seconds: float | None = None) -> Path:
        limit = ["-t", str(max_seconds)] if max_seconds else []
        run_command(["ffmpeg", "-y", "-v", "error", "-i", str(source), *limit, "-ac", "1", "-ar", "16000",
                     str(destination)])
        return destination
