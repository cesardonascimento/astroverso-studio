import io

from fastapi.testclient import TestClient
from PIL import Image

from segment_service import main
from segment_service.detect_gpu import GpuInfo
from segment_service.keep_model import GpuBusy
from segment_service.segment_objects import NothingFound, Segment


class FakeSegmenter:
    def __init__(self, error=None):
        self.error = error
        self.queries = []

    def execute(self, image, query, choice):
        self.queries.append(query)
        if self.error:
            raise self.error
        return Segment(Image.new("RGBA", (20, 10), (255, 0, 0, 255)), (5, 6, 25, 16), 0.91)


def png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (64, 36), "#123456").save(buffer, "PNG")
    return buffer.getvalue()


def client_with(monkeypatch, segmenter) -> TestClient:
    monkeypatch.setattr(main.DetectGpu, "execute", lambda self: GpuInfo("RTX", 12000, 10000, (12, 0)))
    monkeypatch.setattr(main, "segmenter", lambda: segmenter)
    main.segment_choice.cache_clear()
    return TestClient(main.app)


def test_health_and_segment(monkeypatch):
    fake = FakeSegmenter()
    client = client_with(monkeypatch, fake)
    health = client.get("/health").json()
    assert health["ready"] and health["tool"] == "florence2+sam2"
    assert (health["model"], health["device"], health["precision"]) == ("large", "cuda", "bfloat16")
    response = client.post("/segment", files={"image": ("a.png", png())}, data={"query": " red ball "})
    assert response.status_code == 200 and response.headers["x-box"] == "5,6,25,16"
    assert Image.open(io.BytesIO(response.content)).size == (20, 10) and fake.queries == ["red ball"]


def test_errors_become_status_codes(monkeypatch):
    assert client_with(monkeypatch, FakeSegmenter()).post(
        "/segment", files={"image": ("a.png", png())}, data={"query": " "}).status_code == 422
    missing = client_with(monkeypatch, FakeSegmenter(NothingFound("nada encontrado")))
    assert missing.post("/segment", files={"image": ("a.png", png())}, data={"query": "x"}).status_code == 404
    busy = client_with(monkeypatch, FakeSegmenter(GpuBusy("GPU ocupada")))
    assert busy.post("/segment", files={"image": ("a.png", png())}, data={"query": "x"}).status_code == 409
    assert busy.post("/release").json() == {"released": False}
