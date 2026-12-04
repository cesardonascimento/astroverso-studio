import pytest

from cutout_service.resolve_model import ResolveCutoutModel


@pytest.mark.parametrize("model, device, vram, ram, expected", [
    ("auto", "auto", 12000, 4000, ("birefnet-portrait", "cuda")),
    ("auto", "auto", 3000, 4000, ("birefnet-general-lite", "cuda")),
    ("auto", "auto", 1000, 16000, ("birefnet-portrait", "cpu")),
    ("auto", "auto", None, 16000, ("birefnet-portrait", "cpu")),
    ("auto", "auto", None, 4000, ("isnet-general-use", "cpu")),
    ("auto", "auto", None, 1500, ("u2net_human_seg", "cpu")),
    ("auto", "auto", None, None, ("birefnet-portrait", "cpu")),
    ("auto", "cuda", 1000, 16000, ("birefnet-general-lite", "cuda")),
    ("auto", "cpu", 12000, 4000, ("isnet-general-use", "cpu")),
    ("birefnet-general", "auto", 12000, 1000, ("birefnet-general", "cuda")),
    ("birefnet-general", "auto", None, 1000, ("birefnet-general", "cpu")),
])
def test_cutout_model_follows_the_hardware(model, device, vram, ram, expected):
    choice = ResolveCutoutModel().execute(model, device, vram, ram)
    assert (choice.model, choice.device) == expected


def test_reason_says_why():
    assert ResolveCutoutModel().execute("auto", "auto", 12000, 4000).reason == "12000 MB de VRAM na placa"
    assert "sem GPU NVIDIA" in ResolveCutoutModel().execute("auto", "auto", None, 16000).reason
