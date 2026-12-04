import io
import os

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from cutout_service import main
from cutout_service.detect_gpu import GpuInfo
from cutout_service.keep_model import KeepModel, ModelSlot
from cutout_service.remove_background import RemoveBackground, load_session
from cutout_service.resolve_model import CutoutChoice


class FakeRemover:
    def execute(self, image, choice):
        return Image.new("RGBA", image.size, (0, 255, 0, 255))


def png(size=(64, 36)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, "#123456").save(buffer, "PNG")
    return buffer.getvalue()


def test_health_and_cutout(monkeypatch):
    monkeypatch.setattr(main.DetectGpu, "execute", lambda self: GpuInfo("RTX", 12000, 10000, (12, 0)))
    monkeypatch.setattr(main, "remover", lambda: FakeRemover())
    main.cutout_choice.cache_clear()
    client = TestClient(main.app)
    health = client.get("/health").json()
    assert health["ready"] and health["tool"] == "rembg"
    assert (health["model"], health["device"], health["gpu"]["capability"]) == ("birefnet-portrait", "cuda", "12.0")
    response = client.post("/cutout", files={"image": ("a.png", png())})
    result = Image.open(io.BytesIO(response.content))
    assert response.headers["content-type"] == "image/png" and result.mode == "RGBA" and result.size == (64, 36)


def test_without_gpu_runs_on_the_cpu(monkeypatch):
    monkeypatch.setattr(main.DetectGpu, "execute", lambda self: None)
    main.cutout_choice.cache_clear()
    health = TestClient(main.app).get("/health").json()
    assert health["gpu"] is None and health["device"] == "cpu" and "sem GPU" in health["reason"]


@pytest.mark.skipif(not os.environ.get("CUTOUT_REAL_MODEL"),
                    reason="baixa o modelo de verdade; use CUTOUT_REAL_MODEL=1")
def test_real_model_cuts_a_drawn_figure():
    image = Image.new("RGB", (512, 512), "#E8E8E8")
    draw = ImageDraw.Draw(image)
    draw.ellipse((196, 80, 316, 220), fill="#8B5A3C")
    draw.rounded_rectangle((150, 220, 362, 512), radius=60, fill="#1F3A93")
    remover = RemoveBackground(KeepModel(ModelSlot(), load_session, 60))
    cut = remover.execute(image, CutoutChoice("birefnet-general-lite", "cpu", "teste"))
    alpha = cut.getchannel("A")
    coverage = sum(1 for value in alpha.getdata() if value > 127) / (512 * 512)
    assert 0.05 < coverage < 0.8


def test_release_answers_even_with_nothing_loaded():
    assert TestClient(main.app).post("/release").json() == {"released": False}
