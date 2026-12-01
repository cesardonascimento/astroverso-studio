from pathlib import Path

from app.lib.ffmpeg.run_command import run_command


class ExtractFrames:
    def execute(self, source: Path, folder: Path, times: list[float], width: int = 768) -> list[Path]:
        folder.mkdir(parents=True, exist_ok=True)
        frames = []
        for index, time in enumerate(times):
            frame = folder / f"quadro-{index:02d}.jpg"
            run_command(["ffmpeg", "-y", "-v", "error", "-ss", f"{time:.2f}", "-i", str(source), "-frames:v", "1",
                         "-vf", f"scale='min({width},iw)':-2", "-q:v", "4", str(frame)])
            frames.append(frame)
        return frames
