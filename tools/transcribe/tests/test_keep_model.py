import time

from transcribe_service.keep_model import FreeModel, KeepModel, ModelSlot


def test_model_is_reused_and_released_when_idle():
    loads = []
    keeper = KeepModel(ModelSlot(), lambda key: loads.append(key) or object(), idle_seconds=0.2)
    first = keeper.execute(("large-v3", "float16"), lambda model: model)
    second = keeper.execute(("large-v3", "float16"), lambda model: model)
    assert first is second and len(loads) == 1
    time.sleep(0.4)
    keeper.execute(("large-v3", "float16"), lambda model: model)
    assert len(loads) == 2


def test_another_choice_loads_another_model():
    loads = []
    keeper = KeepModel(ModelSlot(), lambda key: loads.append(key) or object(), idle_seconds=60)
    keeper.execute(("large-v3", "float16"), lambda model: model)
    keeper.execute(("medium", "int8_float16"), lambda model: model)
    assert loads == [("large-v3", "float16"), ("medium", "int8_float16")]


def test_free_model_empties_the_slot_and_the_next_call_loads_again():
    loads = []
    slot = ModelSlot()
    keeper = KeepModel(slot, lambda key: loads.append(key) or object(), idle_seconds=60)
    keeper.execute(("modelo", "cuda"), lambda model: model)
    assert FreeModel(slot).execute() is True and slot.model is None
    assert FreeModel(slot).execute() is False
    keeper.execute(("modelo", "cuda"), lambda model: model)
    assert len(loads) == 2
