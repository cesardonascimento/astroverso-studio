import io

from fastapi.testclient import TestClient
from PIL import Image

from segment_service import main
from segment_service.detect_gpu import GpuInfo
from segment_service.keep_model import GpuBusy
from segment_service.segment_objects import FillsTheImage, NothingFound, Segment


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
    whole = client_with(monkeypatch, FakeSegmenter(FillsTheImage("ocupa a imagem")))
    assert whole.post("/segment", files={"image": ("a.png", png())}, data={"query": "x"}).status_code == 422
    busy = client_with(monkeypatch, FakeSegmenter(GpuBusy("GPU ocupada")))
    assert busy.post("/segment", files={"image": ("a.png", png())}, data={"query": "x"}).status_code == 409
    assert busy.post("/release").json() == {"released": False}


def test_segment_refuses_whole_image_boxes_and_fragmented_masks(monkeypatch):
    import numpy
    import pytest

    from segment_service import segment_objects

    picture = Image.new("RGB", (100, 100))
    monkeypatch.setattr(segment_objects, "find_box", lambda models, image, query: [0, 0, 95, 95])
    with pytest.raises(FillsTheImage):
        segment_objects.segment(None, picture, "note")
    monkeypatch.setattr(segment_objects, "find_box", lambda models, image, query: [10, 10, 60, 60])
    sparse = numpy.zeros((100, 100), dtype=bool)
    sparse[10:60:5, 10:60:5] = True
    sparse[20:30, 20:30] = True
    monkeypatch.setattr(segment_objects, "cut_box", lambda models, image, box: (sparse, 0.9))
    with pytest.raises(NothingFound):
        segment_objects.segment(None, picture, "note")
    solid = numpy.zeros((100, 100), dtype=bool)
    solid[10:60, 15:55] = True
    monkeypatch.setattr(segment_objects, "cut_box", lambda models, image, box: (solid, 0.9))
    found = segment_objects.segment(None, picture, "note")
    assert found.box == (15, 10, 55, 60) and found.image.size == (40, 50)
