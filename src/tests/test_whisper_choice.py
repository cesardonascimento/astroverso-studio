from app.ai.whisper import ResolveWhisperModel, WhisperHardware

MODERN = (8, 9)


def choose(model="auto", device="auto", compute="auto", vram=None, capability=MODERN, ram=16000, cores=12):
    hardware = WhisperHardware(vram, capability if vram is not None else None, ram, cores)
    return ResolveWhisperModel().execute(model, device, compute, hardware)


def test_gpu_size_picks_model_and_precision():
    assert (choose(vram=11000).model, choose(vram=11000).compute_type) == ("large-v3", "float16")
    assert (choose(vram=4000).model, choose(vram=4000).compute_type) == ("large-v3", "int8_float16")
    assert (choose(vram=2500).model, choose(vram=2500).device) == ("medium", "cuda")
    tight = choose(vram=1000)
    assert tight.device == "cpu" and "1000 MB de VRAM" in tight.reason


def test_old_gpu_and_no_gpu_use_the_cpu_by_ram_and_cores():
    old = choose(vram=8000, capability=(6, 1))
    assert old.device == "cpu" and "7.0" in old.reason
    assert (choose().model, choose().device, choose().compute_type) == ("medium", "cpu", "int8")
    assert choose(ram=3000).model == "small" and choose(cores=4).model == "small"
    assert "sem GPU NVIDIA" in choose().reason


def test_values_fixed_in_env_win():
    assert (choose(model="small", vram=11000).model, choose(model="small", vram=11000).compute_type) == \
        ("small", "int8_float16")
    assert choose(vram=11000, compute="float32").compute_type == "float32"
    assert choose(vram=11000, device="cpu").device == "cpu"
    forced = choose(device="cuda", vram=1000)
    assert (forced.device, forced.model) == ("cuda", "medium")
