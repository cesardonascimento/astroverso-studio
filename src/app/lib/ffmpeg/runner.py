import subprocess
from dataclasses import dataclass
from pathlib import Path

import httpx

RUN_TIMEOUT = httpx.Timeout(3600, connect=5)


class VideoToolUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


class LocalRunner:
    def execute(self, program: str, args: list[str], cwd: Path | None) -> CommandResult:
        process = subprocess.run([program, *args], cwd=cwd, capture_output=True, text=True)
        return CommandResult(process.returncode, process.stdout, process.stderr)


class VideoToolRunner:
    def __init__(self, url: str, transport: httpx.BaseTransport | None = None):
        self.url = url
        self.transport = transport

    def execute(self, program: str, args: list[str], cwd: Path | None) -> CommandResult:
        payload = {"tool": program, "args": args, "cwd": str(cwd) if cwd else None}
        try:
            with httpx.Client(base_url=self.url, timeout=RUN_TIMEOUT, transport=self.transport) as client:
                response = client.post("/run", json=payload)
        except httpx.TransportError as error:
            raise VideoToolUnavailable(f"a ferramenta de vídeo não respondeu ({error})") from error
        response.raise_for_status()
        body = response.json()
        return CommandResult(body["returncode"], body["stdout"], body["stderr"])


@dataclass
class RunnerSlot:
    runner: LocalRunner | VideoToolRunner


RUNNER = RunnerSlot(LocalRunner())


def use_runner(runner: LocalRunner | VideoToolRunner) -> None:
    RUNNER.runner = runner
