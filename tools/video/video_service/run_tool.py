import subprocess
from dataclasses import dataclass
from pathlib import Path

PROGRAMS = ("ffmpeg", "ffprobe")


class RefusedCommand(ValueError):
    pass


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


class RunTool:
    def __init__(self, work_dir: Path):
        self.work_dir = work_dir.resolve()

    def execute(self, program: str, args: list[str], cwd: str | None) -> CommandResult:
        if program not in PROGRAMS:
            raise RefusedCommand(f"programa não permitido: {program}")
        folder = self._inside(cwd) if cwd else self.work_dir
        for argument in args:
            if argument.startswith("/"):
                self._inside(argument)
        process = subprocess.run([program, *args], cwd=folder, capture_output=True, text=True)
        return CommandResult(process.returncode, process.stdout, process.stderr)

    def _inside(self, path: str) -> Path:
        resolved = Path(path).resolve()
        if resolved != self.work_dir and self.work_dir not in resolved.parents:
            raise RefusedCommand(f"caminho fora de {self.work_dir}: {path}")
        return resolved
