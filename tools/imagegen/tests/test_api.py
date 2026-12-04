import io

from fastapi.testclient import TestClient
from PIL import Image

from imagegen_service import main
from imagegen_service.detect_gpu import GpuInfo
from imagegen_service.keep_model import GpuBusy


class FakeEditor:
    def __init__(self, error=None):
        self.error = error
        self.calls = []

    def execute(self, images, prompt, choice, seed=0):
        self.calls.append((len(images), prompt, seed))
        if self.error:
            raise self.error
        return Image.new("RGB", images[0].size, "#FF0000")


class FakeGenerator:
    def execute(self, prompt, width, height, seed, choice):
        return Image.new("RGB", (width // 8, height // 8))


class FakeUpscaler:
    def execute(self, image):
        return Image.new(image.mode, (image.width * 4, image.height * 4))


def png(mode="RGB") -> bytes:
    buffer = io.BytesIO()
    Image.new(mode, (32, 18)).save(buffer, "PNG")
    return buffer.getvalue()


def client_with(monkeypatch, gpu, editor=None) -> TestClient:
    monkeypatch.setattr(main.DetectGpu, "execute", lambda self: gpu)
    monkeypatch.setattr(main, "editor", lambda: editor or FakeEditor())
    monkeypatch.setattr(main, "upscaler", lambda: FakeUpscaler())
    monkeypatch.setattr(main, "generator", lambda: FakeGenerator())
    main.imagegen_choice.cache_clear()
    return TestClient(main.app)


def test_health_edit_and_upscale(monkeypatch):
    fake = FakeEditor()
    client = client_with(monkeypatch, GpuInfo("RTX", 12227, 11000, (12, 0)), fake)
    health = client.get("/health").json()
    assert health["ready"] and (health["precision"], health["device"]) == ("fp4", "cuda")
    files = [("images", ("a.png", png())), ("images", ("b.png", png()))]
    response = client.post("/edit", files=files, data={"prompt": " luz ", "seed": "7"})
    assert response.status_code == 200 and fake.calls == [(2, "luz", 7)]
    assert Image.open(io.BytesIO(response.content)).size == (32, 18)
    made = client.post("/generate", data={"prompt": "a red chair", "width": "1344", "height": "768"})
    assert Image.open(io.BytesIO(made.content)).size == (168, 96)
    assert client.post("/generate", data={"prompt": " "}).status_code == 422
    bigger = client.post("/upscale", files={"image": ("a.png", png("RGBA"))})
    assert Image.open(io.BytesIO(bigger.content)).size == (128, 72)


def test_without_gpu_it_is_off_and_busy_is_409(monkeypatch):
    off = client_with(monkeypatch, None)
    assert not off.get("/health").json()["ready"]
    assert off.post("/edit", files={"images": ("a.png", png())}, data={"prompt": "x"}).status_code == 503
    busy = client_with(monkeypatch, GpuInfo("RTX", 12227, 2000, (12, 0)), FakeEditor(GpuBusy("GPU ocupada")))
    assert busy.post("/edit", files={"images": ("a.png", png())}, data={"prompt": "x"}).status_code == 409
    assert busy.post("/release").json() == {"released": False}
