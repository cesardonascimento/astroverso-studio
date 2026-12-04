import os
import subprocess
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from video_service.detect_gpu import DetectGpu
from video_service.run_tool import RefusedCommand, RunTool

app = FastAPI(title="video")
TOOL = "ffmpeg"
WORK_DIR = Path(os.environ.get("WORK_DIR", "/data/work"))


class RunRequest(BaseModel):
    tool: str
    args: list[str]
    cwd: str | None = None


@lru_cache
def ffmpeg_version() -> str:
    first = subprocess.run(["ffmpeg", "-hide_banner", "-version"], capture_output=True, text=True).stdout
    return first.splitlines()[0].split(" ")[2].removeprefix("n") if first else "?"


def describe_gpu() -> dict | None:
    gpu = DetectGpu().execute()
    if gpu is None:
        return None
    capability = f"{gpu.capability[0]}.{gpu.capability[1]}" if gpu.capability else None
    return {"name": gpu.name, "total_mb": gpu.total_mb, "free_mb": gpu.free_mb, "capability": capability}


@app.get("/health")
def health() -> dict:
    return {"ready": True, "tool": TOOL, "model": ffmpeg_version(), "device": "cpu", "precision": None,
            "reason": "render no libx264", "gpu": describe_gpu()}


@app.post("/run")
def run(request: RunRequest) -> dict:
    try:
        result = RunTool(WORK_DIR).execute(request.tool, request.args, request.cwd)
    except RefusedCommand as error:
        raise HTTPException(400, str(error)) from error
    return {"returncode": result.returncode, "stdout": result.stdout, "stderr": result.stderr}


@app.post("/release")
def release() -> dict:
    return {"released": False}
