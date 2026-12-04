import pytest

from transcribe_service.detect_gpu import GpuInfo
from transcribe_service.resolve_model import NoUsableGpu, ResolveWhisperModel


def choose(total_mb, model="auto", compute="auto", capability=(8, 9)):
    return ResolveWhisperModel().execute(model, compute, GpuInfo("GPU", total_mb, 500, capability))


def test_the_card_size_picks_model_and_precision_even_when_a_game_holds_the_vram():
    assert (choose(11000).model, choose(11000).compute_type) == ("large-v3", "float16")
    assert (choose(4000).model, choose(4000).compute_type) == ("large-v3", "int8_float16")
    assert (choose(2500).model, choose(2500).compute_type) == ("medium", "int8_float16")
    assert "11000 MB" in choose(11000).reason and choose(11000).needed_mb == 5500


def test_without_a_usable_gpu_there_is_no_choice():
    with pytest.raises(NoUsableGpu, match="nenhuma GPU"):
        ResolveWhisperModel().execute("auto", "auto", None)
    with pytest.raises(NoUsableGpu, match="7.0"):
        choose(11000, capability=(6, 1))
    with pytest.raises(NoUsableGpu, match="1000 MB"):
        choose(1000)


def test_values_fixed_in_env_win():
    assert (choose(11000, model="small").model, choose(11000, model="small").compute_type) == \
        ("small", "int8_float16")
    assert choose(11000, compute="float32").compute_type == "float32"
