from pathlib import Path

from app.lib.ffmpeg.run_command import run_command

COLUMNS = 4
ROWS = 3


def time_label(seconds: float) -> str:
    minutes, rest = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h{minutes:02d}m{rest:02d}s" if hours else f"{minutes}m{rest:02d}s"


class BuildContactSheets:
    def execute(self, source: Path, folder: Path, times: list[float], tile_width: int = 320) -> list[Path]:
        frames = folder / "quadros"
        frames.mkdir(parents=True, exist_ok=True)
        for index, time in enumerate(times):
            label = ("drawtext=font='DejaVu Sans':text='" + time_label(time) + "':x=6:y=6:fontsize=22"
                     ":fontcolor=white:box=1:boxcolor=black@0.7:boxborderw=4")
            run_command(["ffmpeg", "-y", "-v", "error", "-ss", f"{time:.2f}", "-i", str(source), "-frames:v", "1",
                         "-vf", f"scale={tile_width}:-2,{label}", "-q:v", "4", str(frames / f"{index:04d}.jpg")])
        per_sheet = COLUMNS * ROWS
        sheets = []
        for number, start in enumerate(range(0, len(times), per_sheet)):
            sheet = folder / f"folha-{number:02d}.jpg"
            run_command(["ffmpeg", "-y", "-v", "error", "-framerate", "1", "-start_number", str(start), "-i",
                         str(frames / "%04d.jpg"), "-vf", f"tile={COLUMNS}x{ROWS}:padding=4:color=black",
                         "-frames:v", "1", "-q:v", "4", str(sheet)])
            sheets.append(sheet)
        return sheets
