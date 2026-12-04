import time

from imagegen_service.keep_model import FreeModel, KeepModel, ModelSlot


def test_model_is_reused_and_released_when_idle():
    loads = []
    keeper = KeepModel(ModelSlot(), lambda key: loads.append(key) or object(), idle_seconds=0.2)
    first = keeper.execute(("birefnet-portrait", "cuda"), lambda model: model)
    second = keeper.execute(("birefnet-portrait", "cuda"), lambda model: model)
    assert first is second and len(loads) == 1
    time.sleep(0.4)
    keeper.execute(("birefnet-portrait", "cuda"), lambda model: model)
    assert len(loads) == 2


def test_another_choice_loads_another_model():
    loads = []
    keeper = KeepModel(ModelSlot(), lambda key: loads.append(key) or object(), idle_seconds=60)
    keeper.execute(("birefnet-portrait", "cuda"), lambda model: model)
    keeper.execute(("isnet-general-use", "cpu"), lambda model: model)
    assert loads == [("birefnet-portrait", "cuda"), ("isnet-general-use", "cpu")]


def test_free_model_empties_the_slot_and_the_next_call_loads_again():
    loads = []
    slot = ModelSlot()
    keeper = KeepModel(slot, lambda key: loads.append(key) or object(), idle_seconds=60)
    keeper.execute(("modelo", "cuda"), lambda model: model)
    assert FreeModel(slot).execute() is True and slot.model is None
    assert FreeModel(slot).execute() is False
    keeper.execute(("modelo", "cuda"), lambda model: model)
    assert len(loads) == 2


def test_without_room_on_the_gpu_nothing_is_loaded_and_the_caller_hears_busy():
    import pytest

    from imagegen_service.keep_model import GpuBusy

    slot = ModelSlot()
    loads = []

    def no_room(key):
        raise GpuBusy("GPU ocupada: 800 MB livres")

    with pytest.raises(GpuBusy):
        KeepModel(slot, lambda key: loads.append(key), 60, no_room).execute(("m",), lambda model: None)
    assert loads == [] and slot.model is None


def test_a_cuda_out_of_memory_frees_the_model_and_becomes_busy():
    import pytest

    from imagegen_service.keep_model import GpuBusy

    slot = ModelSlot()

    def explode(model):
        raise RuntimeError("CUDA failed with error out of memory")

    with pytest.raises(GpuBusy, match="sem memória"):
        KeepModel(slot, lambda key: object(), 60).execute(("m",), explode)
    assert slot.model is None


def test_emptying_the_slot_returns_the_cuda_cache(monkeypatch):
    import sys
    import types

    emptied = []
    cuda = types.SimpleNamespace(is_available=lambda: True, empty_cache=lambda: emptied.append(True))
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(cuda=cuda))
    slot = ModelSlot(model=object(), key=("a",))
    slot.empty()
    assert slot.model is None and emptied == [True]
