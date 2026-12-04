import shutil
import tempfile
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from whisper_service.config import service_config
from whisper_service.detect_gpu import DetectGpu
from whisper_service.keep_model import FreeModel, KeepModel, ModelSlot
from whisper_service.resolve_model import NoUsableGpu, ResolveWhisperModel, WhisperChoice
from whisper_service.transcribe import Transcribe, load_whisper

app = FastAPI(title="whisper")
SLOT = ModelSlot()


@lru_cache
def whisper_choice() -> WhisperChoice:
    config = service_config()
    return ResolveWhisperModel().execute(config.model, config.compute_type, DetectGpu().execute())


@lru_cache
def transcriber() -> Transcribe:
    return Transcribe(KeepModel(SLOT, load_whisper, service_config().idle_seconds))


def usable_choice() -> WhisperChoice:
    try:
        return whisper_choice()
    except NoUsableGpu as error:
        raise HTTPException(503, str(error)) from error


@app.get("/health")
def health() -> dict:
    gpu = DetectGpu().execute()
    described = None
    if gpu is not None:
        capability = f"{gpu.capability[0]}.{gpu.capability[1]}" if gpu.capability else None
        described = {"name": gpu.name, "total_mb": gpu.total_mb, "free_mb": gpu.free_mb, "capability": capability}
    try:
        choice = whisper_choice()
    except NoUsableGpu as error:
        return {"gpu": described, "ready": False, "reason": str(error)}
    return {"gpu": described, "ready": True, "model": choice.model, "compute_type": choice.compute_type,
            "reason": choice.reason}


@app.post("/transcribe")
def transcribe(audio: UploadFile = File(...), language: str = Form("")) -> dict:
    choice = usable_choice()
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / (audio.filename or "audio")
        with path.open("wb") as target:
            shutil.copyfileobj(audio.file, target)
        words = transcriber().execute(path, language or None, choice)
    return {"model": choice.model, "words": words}


@app.post("/release")
def release() -> dict:
    return {"released": FreeModel(SLOT).execute()}
