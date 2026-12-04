import io
from functools import lru_cache

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from PIL import Image

from segment_service.config import service_config
from segment_service.detect_gpu import DetectGpu
from segment_service.detect_memory import DetectMemory
from segment_service.keep_model import FreeModel, GpuBusy, KeepModel, ModelSlot
from segment_service.resolve_model import ResolveSegmentModel, SegmentChoice
from segment_service.segment_objects import FillsTheImage, NothingFound, SegmentObjects, load_models

app = FastAPI(title="segment")
TOOL = "florence2+sam2"
SLOT = ModelSlot()


@lru_cache
def segment_choice() -> SegmentChoice:
    gpu = DetectGpu().execute()
    return ResolveSegmentModel().execute(service_config().device, gpu.total_mb if gpu else None,
                                         gpu.capability if gpu else None)


def ensure_room(key: tuple) -> None:
    if key[2] != "cuda":
        return
    gpu = DetectGpu().execute()
    choice = segment_choice()
    if gpu is not None and gpu.free_mb < choice.needed_mb:
        raise GpuBusy(f"GPU ocupada: {gpu.free_mb} MB livres, o {choice.model} pede {choice.needed_mb} MB")


@lru_cache
def segmenter() -> SegmentObjects:
    return SegmentObjects(KeepModel(SLOT, load_models, service_config().idle_seconds, ensure_room))


def describe_gpu() -> dict | None:
    gpu = DetectGpu().execute()
    if gpu is None:
        return None
    capability = f"{gpu.capability[0]}.{gpu.capability[1]}" if gpu.capability else None
    return {"name": gpu.name, "total_mb": gpu.total_mb, "free_mb": gpu.free_mb, "capability": capability}


@app.get("/health")
def health() -> dict:
    choice = segment_choice()
    free_ram = DetectMemory().execute()
    reason = choice.reason if choice.device == "cuda" else f"{choice.reason}; {free_ram or '?'} MB de RAM livres"
    return {"ready": True, "tool": TOOL, "model": choice.model, "device": choice.device,
            "precision": choice.precision, "reason": reason, "gpu": describe_gpu()}


@app.post("/segment")
def segment(image: UploadFile = File(...), query: str = Form(...)) -> Response:
    if not query.strip():
        raise HTTPException(422, "diga o que recortar")
    picture = Image.open(io.BytesIO(image.file.read()))
    try:
        found = segmenter().execute(picture, query.strip(), segment_choice())
    except GpuBusy as error:
        raise HTTPException(409, str(error)) from error
    except NothingFound as error:
        raise HTTPException(404, str(error)) from error
    except FillsTheImage as error:
        raise HTTPException(422, str(error)) from error
    buffer = io.BytesIO()
    found.image.save(buffer, "PNG")
    return Response(buffer.getvalue(), media_type="image/png",
                    headers={"X-Box": ",".join(str(value) for value in found.box), "X-Score": f"{found.score:.3f}"})


@app.post("/release")
def release() -> dict:
    return {"released": FreeModel(SLOT).execute()}
