import io
from functools import lru_cache

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from PIL import Image

from imagegen_service.config import service_config
from imagegen_service.detect_gpu import DetectGpu
from imagegen_service.edit_image import EditImage, load_editor
from imagegen_service.generate_image import GenerateImage, load_generator
from imagegen_service.keep_model import FreeModel, GpuBusy, KeepModel, ModelSlot
from imagegen_service.resolve_model import (EDIT_NEEDED_MB, GENERATE_NEEDED_MB, UPSCALE_NEEDED_MB, ImagegenChoice,
                                            ResolveImagegenModel)
from imagegen_service.upscale_image import UpscaleImage, load_upscaler

app = FastAPI(title="imagegen")
TOOL = "diffusers+nunchaku"
SLOT = ModelSlot()
NEEDED = {"edit": EDIT_NEEDED_MB, "upscale": UPSCALE_NEEDED_MB, "generate": GENERATE_NEEDED_MB}
LOADERS = {"edit": load_editor, "upscale": load_upscaler, "generate": load_generator}


@lru_cache
def imagegen_choice() -> ImagegenChoice:
    gpu = DetectGpu().execute()
    return ResolveImagegenModel().execute(gpu.total_mb if gpu else None, gpu.capability if gpu else None)


def ensure_room(key: tuple) -> None:
    gpu = DetectGpu().execute()
    needed = NEEDED[key[0]]
    if gpu is not None and gpu.free_mb < needed:
        raise GpuBusy(f"GPU ocupada: {gpu.free_mb} MB livres, o {key[0]} pede {needed} MB")


def load(key: tuple):
    return LOADERS[key[0]](key)


@lru_cache
def keeper() -> KeepModel:
    return KeepModel(SLOT, load, service_config().idle_seconds, ensure_room)


def editor() -> EditImage:
    return EditImage(keeper())


def generator() -> GenerateImage:
    return GenerateImage(keeper())


def upscaler() -> UpscaleImage:
    return UpscaleImage(keeper())


def describe_gpu() -> dict | None:
    gpu = DetectGpu().execute()
    if gpu is None:
        return None
    capability = f"{gpu.capability[0]}.{gpu.capability[1]}" if gpu.capability else None
    return {"name": gpu.name, "total_mb": gpu.total_mb, "free_mb": gpu.free_mb, "capability": capability}


@app.get("/health")
def health() -> dict:
    choice = imagegen_choice()
    return {"ready": choice.ready, "tool": TOOL,
            "model": "qwen-image-edit-2509 + z-image-turbo" if choice.ready else None,
            "device": "cuda" if choice.ready else None, "precision": choice.precision or None,
            "reason": choice.reason, "gpu": describe_gpu()}


def png(image: Image.Image) -> Response:
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return Response(buffer.getvalue(), media_type="image/png")


def ready_choice() -> ImagegenChoice:
    choice = imagegen_choice()
    if not choice.ready:
        raise HTTPException(503, choice.reason)
    return choice


@app.post("/edit")
def edit(images: list[UploadFile] = File(...), prompt: str = Form(...), seed: int = Form(0)) -> Response:
    choice = ready_choice()
    if not prompt.strip():
        raise HTTPException(422, "diga o que editar")
    pictures = [Image.open(io.BytesIO(upload.file.read())) for upload in images]
    try:
        return png(editor().execute(pictures, prompt.strip(), choice, seed))
    except GpuBusy as error:
        raise HTTPException(409, str(error)) from error


@app.post("/generate")
def generate(prompt: str = Form(...), width: int = Form(1344), height: int = Form(768), seed: int = Form(0)) -> Response:
    choice = ready_choice()
    if not prompt.strip():
        raise HTTPException(422, "diga o que gerar")
    try:
        return png(generator().execute(prompt.strip(), width, height, seed, choice))
    except GpuBusy as error:
        raise HTTPException(409, str(error)) from error


@app.post("/upscale")
def upscale(image: UploadFile = File(...)) -> Response:
    ready_choice()
    picture = Image.open(io.BytesIO(image.file.read()))
    try:
        return png(upscaler().execute(picture))
    except GpuBusy as error:
        raise HTTPException(409, str(error)) from error


@app.post("/release")
def release() -> dict:
    return {"released": FreeModel(SLOT).execute()}
