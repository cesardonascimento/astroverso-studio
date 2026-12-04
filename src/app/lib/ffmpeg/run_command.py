from pathlib import Path

from app.lib.ffmpeg.runner import RUNNER, CommandResult


class FFmpegError(RuntimeError):
    pass


def run_tool(args: list[str], cwd: Path | None = None) -> CommandResult:
    return RUNNER.runner.execute(args[0], args[1:], cwd)


def run_command(args: list[str], cwd: Path | None = None) -> str:
    result = run_tool(args, cwd)
    if result.returncode != 0:
        raise FFmpegError(f"{args[0]} falhou ({result.returncode}): {result.stderr[-3000:]}")
    return result.stderr
