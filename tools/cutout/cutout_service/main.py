import io
from functools import lru_cache

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import Response
from PIL import Image

from cutout_service.config import service_config
from cutout_service.detect_gpu import DetectGpu
from cutout_service.detect_memory import DetectMemory
from cutout_service.keep_model import FreeModel, KeepModel, ModelSlot
from cutout_service.remove_background import RemoveBackground, load_session
from cutout_service.resolve_model import CutoutChoice, ResolveCutoutModel

app = FastAPI(title="cutout")
TOOL = "rembg"
SLOT = ModelSlot()


@lru_cache
def cutout_choice() -> CutoutChoice:
    config = service_config()
    gpu = DetectGpu().execute()
    return ResolveCutoutModel().execute(config.model, config.device, gpu.free_mb if gpu else None,
                                        DetectMemory().execute())


@lru_cache
def remover() -> RemoveBackground:
    return RemoveBackground(KeepModel(SLOT, load_session, service_config().idle_seconds))


def describe_gpu() -> dict | None:
    gpu = DetectGpu().execute()
    if gpu is None:
        return None
    capability = f"{gpu.capability[0]}.{gpu.capability[1]}" if gpu.capability else None
    return {"name": gpu.name, "total_mb": gpu.total_mb, "free_mb": gpu.free_mb, "capability": capability}


@app.get("/health")
def health() -> dict:
    choice = cutout_choice()
    return {"ready": True, "tool": TOOL, "model": choice.model, "device": choice.device, "precision": None,
            "reason": choice.reason, "gpu": describe_gpu()}


@app.post("/cutout")
def cutout(image: UploadFile = File(...)) -> Response:
    picture = Image.open(io.BytesIO(image.file.read()))
    result = remover().execute(picture, cutout_choice())
    buffer = io.BytesIO()
    result.save(buffer, "PNG")
    return Response(buffer.getvalue(), media_type="image/png")


@app.post("/release")
def release() -> dict:
    return {"released": FreeModel(SLOT).execute()}
