from fastapi.testclient import TestClient

from transcribe_service import main
from transcribe_service.detect_gpu import GpuInfo


class FakeTranscriber:
    def execute(self, audio, language, choice):
        return [{"text": audio.read_text(), "start": 0.0, "end": 0.5, "language": language}]


def test_health_and_transcribe_with_a_gpu(monkeypatch):
    monkeypatch.setattr(main.DetectGpu, "execute", lambda self: GpuInfo("RTX", 12000, 10000, (12, 0)))
    monkeypatch.setattr(main, "transcriber", lambda: FakeTranscriber())
    main.whisper_choice.cache_clear()
    client = TestClient(main.app)
    health = client.get("/health").json()
    assert health["ready"] and health["tool"] == "faster-whisper" and health["model"] == "large-v3"
    assert (health["device"], health["precision"], health["gpu"]["capability"]) == ("cuda", "float16", "12.0")
    response = client.post("/transcribe", files={"audio": ("a.wav", b"oi")}, data={"language": "pt-BR"})
    assert response.json() == {"model": "large-v3",
                               "words": [{"text": "oi", "start": 0.0, "end": 0.5, "language": "pt-BR"}]}


def test_without_gpu_health_says_why_and_transcribe_refuses(monkeypatch):
    monkeypatch.setattr(main.DetectGpu, "execute", lambda self: None)
    main.whisper_choice.cache_clear()
    client = TestClient(main.app)
    health = client.get("/health").json()
    assert not health["ready"] and health["gpu"] is None and "nenhuma GPU" in health["reason"]
    assert client.post("/transcribe", files={"audio": ("a.wav", b"oi")}).status_code == 503


def test_release_answers_even_with_nothing_loaded():
    assert TestClient(main.app).post("/release").json() == {"released": False}
