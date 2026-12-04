import io

import httpx
import pytest
from PIL import Image

from app.ai.cutout import CutoutUnavailable, RemoveBackground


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


def test_tool_down_is_unavailable():
    def refuse(request):
        raise httpx.ConnectError("sem rota")

    with pytest.raises(CutoutUnavailable):
        RemoveBackground("http://cutout:8000", transport=httpx.MockTransport(refuse)).execute(Image.new("RGB", (10, 10)))


def test_the_gpu_is_taken_before_the_cutout():
    calls = []

    def answer(request):
        calls.append(request.url.path)
        return httpx.Response(200, content=person_png(), headers={"content-type": "image/png"})

    RemoveBackground("http://cutout:8000", lambda: calls.append("gpu"), httpx.MockTransport(answer)).execute(
        Image.new("RGB", (100, 100)))
    assert calls == ["gpu", "/cutout"]
