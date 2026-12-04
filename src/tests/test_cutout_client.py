import io

import httpx
import pytest
from PIL import Image

from app.ai.cutout import CheckCutout, CutoutUnavailable, RemoveBackground
from app.ai.gpu import FreeGpu


def person_png() -> bytes:
    cut = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    cut.paste(Image.new("RGBA", (20, 50), (255, 0, 0, 255)), (40, 30))
    buffer = io.BytesIO()
    cut.save(buffer, "PNG")
    return buffer.getvalue()


def test_cutout_comes_from_the_service_cropped_with_its_coverage():
    def answer(request):
        assert request.url.path == "/cutout" and b"image/png" in request.content
        return httpx.Response(200, content=person_png(), headers={"content-type": "image/png"})

    cutout = RemoveBackground("http://cutout:8000", transport=httpx.MockTransport(answer)).execute(Image.new("RGB", (100, 100)))
    assert cutout.coverage == pytest.approx(0.1) and cutout.image.size == (24, 54)


def test_service_down_is_unavailable():
    def refuse(request):
        raise httpx.ConnectError("sem rota")

    with pytest.raises(CutoutUnavailable):
        RemoveBackground("http://cutout:8000", transport=httpx.MockTransport(refuse)).execute(Image.new("RGB", (10, 10)))
    assert CheckCutout("http://cutout:8000", httpx.MockTransport(refuse)).execute() is None


def test_health_carries_the_gpu_and_the_choice():
    body = {"gpu": {"name": "RTX", "total_mb": 12227, "free_mb": 9000, "capability": "12.0"},
            "model": "birefnet-portrait", "device": "cuda", "reason": "9000 MB de VRAM livres"}
    status = CheckCutout("http://cutout:8000", httpx.MockTransport(lambda request: httpx.Response(200, json=body)))
    result = status.execute()
    assert (result.model, result.device, result.gpu.name, result.gpu.capability) == \
        ("birefnet-portrait", "cuda", "RTX", "12.0")


def test_other_gpu_services_release_their_models_before_the_cutout():
    calls = []

    def answer(request):
        calls.append(f"{request.url.host}{request.url.path}")
        if request.url.path == "/release":
            return httpx.Response(200, json={"released": True})
        return httpx.Response(200, content=person_png(), headers={"content-type": "image/png"})

    mock = httpx.MockTransport(answer)
    RemoveBackground("http://cutout:8000", FreeGpu(["http://whisper:8000"], mock), mock).execute(
        Image.new("RGB", (100, 100)))
    assert calls == ["whisper/release", "cutout/cutout"]


def test_a_service_that_is_down_does_not_block_the_release():
    def refuse(request):
        raise httpx.ConnectError("sem rota")

    FreeGpu(["http://whisper:8000"], httpx.MockTransport(refuse)).execute()
