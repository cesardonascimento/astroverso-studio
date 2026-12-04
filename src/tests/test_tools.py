from pathlib import Path

import httpx

from app.lib.tools import CheckTool, TakeGpu, Tool, ToolStatus
from app.services.settings import DescribeSettings
from app.services.tools import ToolsState

TRANSCRIBE = Tool("transcribe", "Transcrição", "http://transcribe:8000", uses_gpu=True)
CUTOUT = Tool("cutout", "Recorte de pessoas", "http://cutout:8000", uses_gpu=True)
DOWNLOAD = Tool("download", "Download", "http://download:8000", uses_gpu=False)
GPU = {"name": "RTX", "total_mb": 12227, "free_mb": 9000, "capability": "12.0"}


def refuse(request):
    raise httpx.ConnectError("sem rota")


def test_health_follows_the_single_contract():
    body = {"ready": True, "tool": "faster-whisper", "model": "large-v3", "device": "cuda", "precision": "float16",
            "reason": "9000 MB de VRAM livres", "gpu": GPU}
    status = CheckTool(httpx.MockTransport(lambda request: httpx.Response(200, json=body))).execute(TRANSCRIBE)
    assert status.online and status.ready and (status.engine, status.model, status.precision) == \
        ("faster-whisper", "large-v3", "float16")
    assert status.gpu.capability == "12.0"
    down = CheckTool(httpx.MockTransport(refuse)).execute(CUTOUT)
    assert not down.online and "http://cutout:8000" in down.reason
    old = CheckTool(httpx.MockTransport(lambda request: httpx.Response(200, json={"model": "x"}))).execute(CUTOUT)
    assert old.online and not old.ready and "contrato" in old.reason


def test_taking_the_gpu_releases_only_the_other_gpu_tools():
    released = []

    def answer(request):
        if request.url.host == "cutout":
            raise httpx.ConnectError("fora do ar")
        released.append(request.url.host)
        return httpx.Response(200, json={"released": True})

    TakeGpu([TRANSCRIBE, CUTOUT, DOWNLOAD, Tool("imagegen", "Imagens", "http://imagegen:8000", True)],
            httpx.MockTransport(answer)).execute("transcribe")
    assert released == ["imagegen"]


def test_settings_describe_each_tool_the_gpu_and_the_features():
    statuses = [ToolStatus(TRANSCRIBE, online=True, ready=False, engine="faster-whisper",
                           reason="nenhuma GPU NVIDIA visível no container"),
                ToolStatus(CUTOUT, online=True, ready=True, engine="rembg", model="birefnet-portrait", device="cuda",
                           reason="9000 MB de VRAM livres"),
                ToolStatus(DOWNLOAD, online=False, reason="não respondeu em http://download:8000")]
    state = ToolsState(checking=False, statuses={status.tool.name: status for status in statuses})
    rows = {row.label: row.value for row in DescribeSettings().execute(statuses, state)}
    from app.services.settings import DescribeTool
    lines = [DescribeTool().execute(status) for status in statuses]
    assert lines[0] == "desligada: nenhuma GPU NVIDIA visível no container"
    assert lines[1] == "rembg · birefnet-portrait em CUDA · 9000 MB de VRAM livres"
    assert lines[2].startswith("fora do ar") and "Transcrição" not in rows
    assert rows["GPU"] == "nenhuma"
    assert rows["Gerações"].startswith("desligada: falta") and "Transcrição (nenhuma GPU" in rows["Gerações"]
    assert rows["Thumbs"].startswith("desligada: falta") and "Transcrição" in rows["Thumbs"]


def test_startup_check_retries_until_every_tool_answers():
    from app.services.tools import CheckToolsOnStartup

    answers = [[ToolStatus(TRANSCRIBE, online=False, reason="não respondeu")],
               [ToolStatus(TRANSCRIBE, online=True, ready=True)]]
    state = ToolsState()
    CheckToolsOnStartup(state, lambda: answers.pop(0), attempts=5, wait_seconds=0).execute()
    assert not state.checking and state.statuses["transcribe"].ready and answers == []


def test_feature_pages_explain_what_is_missing_and_create_nothing(client, session, tools_ready):
    from app.lib.tools import ToolStatus as Status
    from app.models import Generation, Thumbnail

    tools_ready.statuses["transcribe"] = Status(TRANSCRIBE, online=True, ready=False,
                                                reason="nenhuma GPU NVIDIA visível no container")
    page = client.get("/generations")
    assert page.status_code == 503 and "Gerações está desligado" in page.text
    assert "nenhuma GPU NVIDIA visível no container" in page.text and "./studio install" in page.text
    assert 'href="/"' in page.text
    assert client.get("/thumbnails/new").status_code == 503
    client.post("/generations", data={"url": "https://www.youtube.com/watch?v=abc"})
    client.post("/thumbnails", data={"source_kind": "youtube", "url": "https://www.youtube.com/watch?v=abc"})
    assert session.query(Generation).count() == 0 and session.query(Thumbnail).count() == 0
    fragment = client.get("/thumbnails/1/progress", headers={"HX-Request": "true"})
    assert fragment.status_code == 503 and "<html" not in fragment.text and "Thumbs está desligado" in fragment.text


def test_while_checking_the_page_asks_to_wait(client, tools_ready):
    tools_ready.checking = True
    page = client.get("/generations")
    assert page.status_code == 503 and "Verificando as ferramentas" in page.text


def test_identity_of_the_channel_thumbnails_stays_on(client, tools_ready):
    tools_ready.statuses.clear()
    response = client.post("/accounts", data={"network": "youtube", "name": "Canal", "markets": ["BR"]},
                           follow_redirects=False)
    account_id = int(response.headers["location"].rsplit("/", 1)[1])
    assert client.get(f"/accounts/{account_id}/thumbnails").status_code == 200


def test_video_runner_sends_the_command_to_the_tool(tmp_path):
    from app.lib.ffmpeg import VideoToolRunner, VideoToolUnavailable

    def answer(request):
        import json
        body = json.loads(request.content)
        assert request.url.path == "/run" and body == {"tool": "ffprobe", "args": ["-version"], "cwd": str(tmp_path)}
        return httpx.Response(200, json={"returncode": 0, "stdout": "ffprobe version 8.1", "stderr": ""})

    result = VideoToolRunner("http://video:8000", httpx.MockTransport(answer)).execute("ffprobe", ["-version"], tmp_path)
    assert result.returncode == 0 and result.stdout.startswith("ffprobe")
    import pytest
    with pytest.raises(VideoToolUnavailable):
        VideoToolRunner("http://video:8000", httpx.MockTransport(refuse)).execute("ffmpeg", [], None)


def test_download_client_returns_the_video_info(tmp_path):
    import json

    import pytest

    from app.lib.youtube import DownloadFailed, DownloadVideo

    cookies = tmp_path / "cookies.txt"
    cookies.write_text("# Netscape", encoding="utf-8")

    def answer(request):
        body = json.loads(request.content)
        if body["url"].endswith("sumiu"):
            return httpx.Response(422, json={"detail": "Video unavailable"})
        assert body == {"url": "https://youtu.be/abc", "folder": "/data/work/1/download", "cookies": "# Netscape"}
        return httpx.Response(200, json={"id": "abc", "title": "T", "channel": "C", "duration_s": 61.0,
                                         "language": "pt", "path": "/data/work/1/download/source.mp4",
                                         "automatic_captions": {}, "subtitles": {}})

    client = DownloadVideo("http://download:8000", str(cookies), httpx.MockTransport(answer))
    video = client.execute("https://youtu.be/abc", Path("/data/work/1/download"))
    assert video.path == Path("/data/work/1/download/source.mp4") and video.duration_s == 61.0
    with pytest.raises(DownloadFailed, match="unavailable"):
        client.execute("https://youtu.be/sumiu", Path("/data/work/1/download"))
    with pytest.raises(DownloadFailed, match="não respondeu"):
        DownloadVideo("http://download:8000", "", httpx.MockTransport(refuse)).execute("u", Path("/data/work/x"))


def test_nvenc_is_used_only_when_the_video_tool_has_it():
    from app.services.tools import ResolveEncoder

    video = Tool("video", "Vídeo (FFmpeg)", "http://video:8000", False)
    with_nvenc = ToolsState(checking=False, statuses={"video": ToolStatus(video, online=True, ready=True,
                                                                           device="nvenc")})
    without = ToolsState(checking=False, statuses={"video": ToolStatus(video, online=True, ready=True, device="cpu")})
    assert ResolveEncoder(with_nvenc).execute("h264_nvenc") == "h264_nvenc"
    assert ResolveEncoder(without).execute("h264_nvenc") == "libx264"
    assert ResolveEncoder(with_nvenc).execute("libx264") == "libx264"


def test_a_busy_gpu_makes_the_job_wait_without_losing_an_attempt(session):
    import pytest

    from app.ai.cutout import RemoveBackground
    from app.ai.transcribe import TranscribeAudio
    from app.lib.tools import GpuBusy
    from app.models import Job, JobState
    from app.worker.hold_waiting_job import HoldWaitingJob

    busy = httpx.MockTransport(lambda request: httpx.Response(409, json={"detail": "GPU ocupada: 800 MB livres"}))
    with pytest.raises(GpuBusy, match="800 MB"):
        TranscribeAudio("http://transcribe:8000", transport=busy).execute(Path("/dev/null"), "pt")
    from PIL import Image
    with pytest.raises(GpuBusy):
        RemoveBackground("http://cutout:8000", transport=busy).execute(Image.new("RGB", (4, 4)))
    job = Job(step="transcribe", attempts=2)
    session.add(job)
    session.flush()
    assert HoldWaitingJob().execute(job, GpuBusy("GPU ocupada")) and job.attempts == 1 and job.state == JobState.QUEUED
