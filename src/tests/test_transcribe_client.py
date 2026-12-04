import httpx
import pytest

from app.ai.whisper import CheckWhisper, TranscribeAudio, WhisperUnavailable
from app.lib.media import Word


def transport(handler):
    return httpx.MockTransport(handler)


def test_transcription_comes_from_the_service(tmp_path):
    audio = tmp_path / "audio16k.wav"
    audio.write_bytes(b"wav")

    def answer(request):
        assert request.url.path == "/transcribe" and b"pt-BR" in request.content and b"wav" in request.content
        return httpx.Response(200, json={"model": "large-v3", "words": [{"text": "oi", "start": 0.1, "end": 0.4}]})

    transcript = TranscribeAudio("http://whisper:8000", transport=transport(answer)).execute(audio, "pt-BR")
    assert transcript.model == "large-v3" and transcript.words == [Word("oi", 0.1, 0.4)]


def test_service_down_or_without_gpu_is_unavailable(tmp_path):
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"wav")

    def refuse(request):
        raise httpx.ConnectError("sem rota")

    with pytest.raises(WhisperUnavailable, match="não respondeu"):
        TranscribeAudio("http://whisper:8000", transport=transport(refuse)).execute(audio, None)
    without_gpu = transport(lambda request: httpx.Response(503, json={"detail": "nenhuma GPU NVIDIA"}))
    with pytest.raises(WhisperUnavailable, match="nenhuma GPU"):
        TranscribeAudio("http://whisper:8000", transport=without_gpu).execute(audio, None)


def test_health_describes_the_choice_or_none_when_down():
    ready = transport(lambda request: httpx.Response(200, json={
        "ready": True, "model": "large-v3", "compute_type": "float16", "reason": "9661 MB de VRAM livres"}))
    status = CheckWhisper("http://whisper:8000", ready).execute()
    assert (status.ready, status.model, status.compute_type) == (True, "large-v3", "float16")

    def refuse(request):
        raise httpx.ConnectError("sem rota")

    assert CheckWhisper("http://whisper:8000", transport(refuse)).execute() is None
