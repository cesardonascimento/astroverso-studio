import httpx

from app.lib.tools import CheckTool, TakeGpu, Tool, ToolStatus
from app.services.settings import DescribeSettings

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


def test_settings_list_one_row_per_tool_and_the_gpu():
    statuses = [ToolStatus(TRANSCRIBE, online=True, ready=False, engine="faster-whisper",
                           reason="nenhuma GPU NVIDIA visível no container"),
                ToolStatus(CUTOUT, online=True, ready=True, engine="rembg", model="birefnet-portrait", device="cuda",
                           reason="9000 MB de VRAM livres"),
                ToolStatus(DOWNLOAD, online=False, reason="não respondeu em http://download:8000")]
    rows = {row.label: row.value for row in DescribeSettings().execute(statuses)}
    assert rows["Transcrição"] == "desligada: nenhuma GPU NVIDIA visível no container"
    assert rows["Recorte de pessoas"] == "rembg · birefnet-portrait em CUDA · 9000 MB de VRAM livres"
    assert rows["Download"].startswith("fora do ar")
    assert rows["GPU"] == "nenhuma"
