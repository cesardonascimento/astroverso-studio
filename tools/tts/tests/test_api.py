from fastapi.testclient import TestClient

from tts_service import main
from tts_service.detect_gpu import GpuInfo
from tts_service.keep_model import GpuBusy
from tts_service.resolve_model import ResolveTtsModel
from tts_service.speak import Reference, ReferenceUnreadable, read_reference


class FakeSpeaker:
    def __init__(self, error=None):
        self.error = error
        self.calls = []

    def execute(self, text, language, voice, reference):
        self.calls.append((text, language, voice, reference.text if reference else None))
        if self.error:
            raise self.error
        return b"RIFF-fake"


def client_with(monkeypatch, gpu, speaker=None) -> TestClient:
    monkeypatch.setattr(main.DetectGpu, "execute", lambda self: gpu)
    monkeypatch.setattr(main, "speaker", lambda: speaker or FakeSpeaker())
    main.tts_choice.cache_clear()
    return TestClient(main.app)


def test_designed_and_cloned_voices(monkeypatch):
    fake = FakeSpeaker()
    client = client_with(monkeypatch, GpuInfo("RTX", 12227, 11000, (12, 0)), fake)
    assert client.get("/health").json()["ready"]
    designed = client.post("/speak", data={"text": " Olá ", "language": "pt-BR", "voice": "narrador grave"})
    assert designed.status_code == 200 and designed.headers["content-type"] == "audio/wav"
    cloned = client.post("/speak", data={"text": "Oi", "reference_text": "minha voz"},
                         files={"reference": ("ref.wav", b"wav")})
    assert cloned.status_code == 200
    assert fake.calls == [("Olá", "Portuguese", "narrador grave", None), ("Oi", "Portuguese", "", "minha voz")]
    assert client.post("/speak", data={"text": "Oi"}).status_code == 422
    assert client.post("/speak", data={"text": "Oi", "voice": "x", "language": "xx"}).status_code == 422


def test_without_gpu_it_is_off_and_busy_is_409(monkeypatch):
    off = client_with(monkeypatch, None)
    assert not off.get("/health").json()["ready"]
    assert off.post("/speak", data={"text": "Oi", "voice": "x"}).status_code == 503
    busy = client_with(monkeypatch, GpuInfo("RTX", 12227, 1000, (12, 0)), FakeSpeaker(GpuBusy("GPU ocupada")))
    assert busy.post("/speak", data={"text": "Oi", "voice": "x"}).status_code == 409
    assert not ResolveTtsModel().execute(4096).ready and ResolveTtsModel().execute(6144).ready


def test_unreadable_reference_is_422(monkeypatch):
    client = client_with(monkeypatch, GpuInfo("RTX", 12227, 11000, (12, 0)),
                         FakeSpeaker(ReferenceUnreadable("o áudio de referência não pôde ser lido")))
    answer = client.post("/speak", data={"text": "Oi"}, files={"reference": ("ref.flac", b"lixo")})
    assert answer.status_code == 422 and "referência" in answer.json()["detail"]
    try:
        read_reference(Reference(b"lixo", ""))
    except ReferenceUnreadable:
        return
    raise AssertionError("o áudio ilegível deveria ser recusado")
