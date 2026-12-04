import os
from pathlib import Path

import yt_dlp.version
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from download_service.download import Download, DownloadFailed, RefusedFolder

app = FastAPI(title="download")
TOOL = "yt-dlp"
WORK_DIR = Path(os.environ.get("WORK_DIR", "/data/work"))


class DownloadRequest(BaseModel):
    url: str
    folder: str
    cookies: str = ""


@app.get("/health")
def health() -> dict:
    return {"ready": True, "tool": TOOL, "model": yt_dlp.version.__version__, "device": "cpu", "precision": None,
            "reason": "baixa com o FFmpeg e o Deno da própria ferramenta", "gpu": None}


@app.post("/download")
def download(request: DownloadRequest) -> dict:
    try:
        return Download(WORK_DIR).execute(request.url, request.folder, request.cookies)
    except RefusedFolder as error:
        raise HTTPException(400, str(error)) from error
    except DownloadFailed as error:
        raise HTTPException(422, str(error)) from error


@app.post("/release")
def release() -> dict:
    return {"released": False}
