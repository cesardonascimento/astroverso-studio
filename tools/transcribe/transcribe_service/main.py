import shutil
import tempfile
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from transcribe_service.config import service_config
from transcribe_service.detect_gpu import DetectGpu
from transcribe_service.keep_model import FreeModel, GpuBusy, KeepModel, ModelSlot
from transcribe_service.resolve_model import NoUsableGpu, ResolveWhisperModel, WhisperChoice
from transcribe_service.transcribe import Transcribe, load_whisper

app = FastAPI(title="transcribe")
TOOL = "faster-whisper"
SLOT = ModelSlot()


@lru_cache
def whisper_choice() -> WhisperChoice:
    config = service_config()
    return ResolveWhisperModel().execute(config.model, config.compute_type, DetectGpu().execute())


def ensure_room(key: tuple) -> None:
    gpu = DetectGpu().execute()
    needed = whisper_choice().needed_mb
    if gpu is not None and gpu.free_mb < needed:
        raise GpuBusy(f"GPU ocupada: {gpu.free_mb} MB livres, o {key[0]} pede {needed} MB")


@lru_cache
def transcriber() -> Transcribe:
    return Transcribe(KeepModel(SLOT, load_whisper, service_config().idle_seconds, ensure_room))


def usable_choice() -> WhisperChoice:
    try:
        return whisper_choice()
    except NoUsableGpu as error:
        raise HTTPException(503, str(error)) from error


def describe_gpu() -> dict | None:
    gpu = DetectGpu().execute()
    if gpu is None:
        return None
    capability = f"{gpu.capability[0]}.{gpu.capability[1]}" if gpu.capability else None
    return {"name": gpu.name, "total_mb": gpu.total_mb, "free_mb": gpu.free_mb, "capability": capability}


@app.get("/health")
def health() -> dict:
    gpu = describe_gpu()
    try:
        choice = whisper_choice()
    except NoUsableGpu as error:
        return {"ready": False, "tool": TOOL, "model": None, "device": None, "precision": None,
                "reason": str(error), "gpu": gpu}
    return {"ready": True, "tool": TOOL, "model": choice.model, "device": "cuda", "precision": choice.compute_type,
            "reason": choice.reason, "gpu": gpu}


@app.post("/transcribe")
def transcribe(audio: UploadFile = File(...), language: str = Form("")) -> dict:
    choice = usable_choice()
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / (audio.filename or "audio")
        with path.open("wb") as target:
            shutil.copyfileobj(audio.file, target)
        try:
            words = transcriber().execute(path, language or None, choice)
        except GpuBusy as error:
            raise HTTPException(409, str(error)) from error
    return {"model": choice.model, "words": words}


@app.post("/release")
def release() -> dict:
    return {"released": FreeModel(SLOT).execute()}
