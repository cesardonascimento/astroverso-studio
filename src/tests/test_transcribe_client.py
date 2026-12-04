import httpx
import pytest

from app.ai.transcribe import TranscribeAudio, TranscriptionUnavailable
from app.lib.media import Word


def transport(handler):
    return httpx.MockTransport(handler)


def test_transcription_comes_from_the_tool_after_taking_the_gpu(tmp_path):
    audio = tmp_path / "audio16k.wav"
    audio.write_bytes(b"wav")
    turns = []

    def answer(request):
        assert turns == ["gpu"]
        assert request.url.path == "/transcribe" and b"pt-BR" in request.content and b"wav" in request.content
        return httpx.Response(200, json={"model": "large-v3", "words": [{"text": "oi", "start": 0.1, "end": 0.4}]})

    transcriber = TranscribeAudio("http://transcribe:8000", lambda: turns.append("gpu"), transport(answer))
    transcript = transcriber.execute(audio, "pt-BR")
    assert transcript.model == "large-v3" and transcript.words == [Word("oi", 0.1, 0.4)]


def test_tool_down_or_without_gpu_is_unavailable(tmp_path):
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"wav")

    def refuse(request):
        raise httpx.ConnectError("sem rota")

    with pytest.raises(TranscriptionUnavailable, match="não respondeu"):
        TranscribeAudio("http://transcribe:8000", transport=transport(refuse)).execute(audio, None)
    without_gpu = transport(lambda request: httpx.Response(503, json={"detail": "nenhuma GPU NVIDIA"}))
    with pytest.raises(TranscriptionUnavailable, match="nenhuma GPU"):
        TranscribeAudio("http://transcribe:8000", transport=without_gpu).execute(audio, None)
