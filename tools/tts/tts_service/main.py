from functools import lru_cache

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from tts_service.config import service_config
from tts_service.detect_gpu import DetectGpu
from tts_service.keep_model import FreeModel, GpuBusy, KeepModel, ModelSlot
from tts_service.resolve_model import NEEDED_MB, ResolveTtsModel, TtsChoice, language_name
from tts_service.speak import Reference, ReferenceUnreadable, Speak, load_speaker

app = FastAPI(title="tts")
TOOL = "qwen-tts"
SLOT = ModelSlot()
MAX_CHARS = 5000


@lru_cache
def tts_choice() -> TtsChoice:
    gpu = DetectGpu().execute()
    return ResolveTtsModel().execute(gpu.total_mb if gpu else None)


def ensure_room(key: tuple) -> None:
    gpu = DetectGpu().execute()
    if gpu is not None and gpu.free_mb < NEEDED_MB:
        raise GpuBusy(f"GPU ocupada: {gpu.free_mb} MB livres, a voz pede {NEEDED_MB} MB")


@lru_cache
def speaker() -> Speak:
    return Speak(KeepModel(SLOT, load_speaker, service_config().idle_seconds, ensure_room))


def describe_gpu() -> dict | None:
    gpu = DetectGpu().execute()
    if gpu is None:
        return None
    capability = f"{gpu.capability[0]}.{gpu.capability[1]}" if gpu.capability else None
    return {"name": gpu.name, "total_mb": gpu.total_mb, "free_mb": gpu.free_mb, "capability": capability}


@app.get("/health")
def health() -> dict:
    choice = tts_choice()
    return {"ready": choice.ready, "tool": TOOL, "model": "qwen3-tts-1.7b" if choice.ready else None,
            "device": "cuda" if choice.ready else None, "precision": "bf16" if choice.ready else None,
            "reason": choice.reason, "gpu": describe_gpu()}


@app.post("/speak")
def speak(text: str = Form(...), language: str = Form("pt"), voice: str = Form(""),
          reference: UploadFile | None = File(None), reference_text: str = Form("")) -> Response:
    choice = tts_choice()
    if not choice.ready:
        raise HTTPException(503, choice.reason)
    if not text.strip() or len(text) > MAX_CHARS:
        raise HTTPException(422, f"o texto precisa ter de 1 a {MAX_CHARS} caracteres")
    try:
        language = language_name(language)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    sample = Reference(reference.file.read(), reference_text.strip()) if reference is not None else None
    if sample is None and not voice.strip():
        raise HTTPException(422, "descreva a voz ou mande um áudio de referência")
    try:
        audio = speaker().execute(text.strip(), language, voice.strip(), sample)
    except GpuBusy as error:
        raise HTTPException(409, str(error)) from error
    except ReferenceUnreadable as error:
        raise HTTPException(422, str(error)) from error
    return Response(audio, media_type="audio/wav")


@app.post("/release")
def release() -> dict:
    return {"released": FreeModel(SLOT).execute()}
