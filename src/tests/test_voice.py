import io
import json
import subprocess
import wave
from decimal import Decimal

import httpx
import pytest

from app.ai.tts import ElevenLabsVoice, LocalVoice, VoiceUnavailable
from app.lib.tools import GpuBusy
from app.models import Job, JobState, LlmCall
from app.services.settings import studio_settings
from app.services.voice import VOICE_TEST_STEP
from app.worker import RunJob


def test_local_voice_client_sends_text_and_reference():
    seen = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request.content)
        return httpx.Response(200, content=b"RIFF")

    voice = LocalVoice("http://tts:8000", transport=httpx.MockTransport(answer))
    assert voice.execute("Olá", "pt-BR", "grave", b"ref", "oi") == b"RIFF"
    assert b"Ol\xc3\xa1" in seen[0] and b"referencia" in seen[0]
    busy = LocalVoice("http://tts:8000", transport=httpx.MockTransport(
        lambda request: httpx.Response(409, json={"detail": "GPU ocupada"})))
    with pytest.raises(GpuBusy):
        busy.execute("Olá", "pt", "grave")
    off = LocalVoice("http://tts:8000", transport=httpx.MockTransport(
        lambda request: httpx.Response(503, json={"detail": "sem GPU"})))
    with pytest.raises(VoiceUnavailable, match="sem GPU"):
        off.execute("Olá", "pt", "grave")
    broken = LocalVoice("http://tts:8000", transport=httpx.MockTransport(
        lambda request: httpx.Response(500, text="Internal Server Error")))
    with pytest.raises(VoiceUnavailable, match="500"):
        broken.execute("Olá", "pt", "grave")


def test_elevenlabs_client_charges_by_character():
    seen = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=b"ID3")

    speech = ElevenLabsVoice("chave-falsa", httpx.MockTransport(answer)).execute("a" * 1000, "voz1", "pt-BR")
    body = json.loads(seen[0].content)
    assert seen[0].url.path == "/v1/text-to-speech/voz1" and seen[0].headers["xi-api-key"] == "chave-falsa"
    assert body == {"text": "a" * 1000, "model_id": "eleven_flash_v2_5", "language_code": "pt"}
    assert speech.audio == b"ID3" and speech.cost_usd == Decimal("0.05")
    with pytest.raises(VoiceUnavailable):
        ElevenLabsVoice("", httpx.MockTransport(answer)).execute("a", "voz1", "pt")


def test_voice_test_runs_both_engines_and_shows_the_players(client, session, database_url, test_bucket, tmp_path,
                                                            tools_ready, monkeypatch):
    from app.lib.tools import ToolStatus
    from app.dependencies import tools
    from app.services.voice import run_voice_test

    tts = next(tool for tool in tools() if tool.name == "tts")
    tools_ready.statuses["tts"] = ToolStatus(tts, online=True, ready=True)
    monkeypatch.setattr(studio_settings(), "elevenlabs_api_key", "chave-falsa")
    monkeypatch.setattr(studio_settings(), "elevenlabs_voice_id", "voz1")
    spoken = []

    class Local:
        def execute(self, text, language, voice, reference, reference_text):
            spoken.append((text, voice, reference, reference_text))
            return b"RIFF-local"

    eleven = ElevenLabsVoice("chave-falsa", httpx.MockTransport(lambda request: httpx.Response(200, content=b"ID3")))
    monkeypatch.setattr(run_voice_test, "local_voice", lambda: Local())
    monkeypatch.setattr(run_voice_test, "elevenlabs_voice", lambda: eleven)
    monkeypatch.setattr(run_voice_test, "spending_guard", lambda: None)

    page = client.get("/voice")
    assert page.status_code == 200 and "Gerar as vozes" in page.text
    assert "Para a clonagem sair boa" in page.text and "Gravar agora" in page.text and "MediaRecorder" in page.text
    refused = client.post("/voice", data={"text": "Oi", "engines": ["local"]})
    assert refused.status_code == 422 and "descreva a voz" in refused.text
    response = client.post("/voice", data={"text": "Você sabia?", "language": "pt-BR", "engines": ["local", "elevenlabs"],
                                           "reference_text": "minha voz"},
                           files={"reference": ("ref.flac", flac_sample(tmp_path), "audio/flac")},
                           follow_redirects=False)
    assert response.status_code == 303
    job = session.query(Job).filter(Job.step == VOICE_TEST_STEP).one()
    assert job.state == JobState.QUEUED and job.urgent and job.payload["reference_key"].endswith("referencia.flac")
    RunJob(database_url, tmp_path).execute(job.id)
    session.expire_all()
    job = session.get(Job, job.id)
    assert job.state == JobState.DONE, job.last_error
    assert len(spoken) == 1 and spoken[0][3] == "minha voz"
    with wave.open(io.BytesIO(spoken[0][2])) as sample:
        assert (sample.getnchannels(), sample.getframerate()) == (1, 24000)
    call = session.query(LlmCall).filter(LlmCall.step == VOICE_TEST_STEP).one()
    assert call.model == "eleven_flash_v2_5" and call.input_tokens == len("Você sabia?")
    assert client.get(f"/voice/{job.id}/local").content == b"RIFF-local"
    assert client.get(f"/voice/{job.id}/elevenlabs").content == b"ID3", job.payload["results"]
    listed = client.get("/voice/tests").text
    assert f"/voice/{job.id}/local" in listed and f"/voice/{job.id}/elevenlabs" in listed


def flac_sample(folder) -> bytes:
    path = folder / "ref.flac"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=220:duration=2",
                    "-ac", "2", "-ar", "44100", str(path)], check=True)
    return path.read_bytes()


def test_unreadable_reference_becomes_a_clear_error(client, session, database_url, test_bucket, tmp_path,
                                                    tools_ready, monkeypatch):
    from app.dependencies import tools
    from app.lib.tools import ToolStatus
    from app.services.voice import run_voice_test

    tts = next(tool for tool in tools() if tool.name == "tts")
    tools_ready.statuses["tts"] = ToolStatus(tts, online=True, ready=True)
    monkeypatch.setattr(run_voice_test, "local_voice", lambda: pytest.fail("não deveria chamar a voz local"))
    client.post("/voice", data={"text": "Oi", "voice": "grave", "engines": ["local"]},
                files={"reference": ("ref.wav", b"RIFF-lixo", "audio/wav")}, follow_redirects=False)
    job = session.query(Job).filter(Job.step == VOICE_TEST_STEP).one()
    RunJob(database_url, tmp_path).execute(job.id)
    session.expire_all()
    job = session.get(Job, job.id)
    assert job.state == JobState.DONE and "referência" in job.payload["results"]["local"]["error"]


def test_a_browser_recording_is_accepted(client, session, test_bucket):
    response = client.post("/voice", data={"text": "Oi", "engines": ["local"], "reference_text": "oi"},
                           files={"reference": ("gravacao.webm", b"webm", "audio/webm;codecs=opus")},
                           follow_redirects=False)
    assert response.status_code == 303
    job = session.query(Job).filter(Job.step == VOICE_TEST_STEP).one()
    assert job.payload["reference_key"].endswith("referencia.webm")
