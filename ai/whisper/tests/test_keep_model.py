import time

from whisper_service.keep_model import KeepModel


def test_model_is_reused_and_released_when_idle():
    loads = []
    keeper = KeepModel(lambda key: loads.append(key) or object(), idle_seconds=0.2)
    first = keeper.execute(("large-v3", "float16"), lambda model: model)
    second = keeper.execute(("large-v3", "float16"), lambda model: model)
    assert first is second and len(loads) == 1
    time.sleep(0.4)
    keeper.execute(("large-v3", "float16"), lambda model: model)
    assert len(loads) == 2


def test_another_choice_loads_another_model():
    loads = []
    keeper = KeepModel(lambda key: loads.append(key) or object(), idle_seconds=60)
    keeper.execute(("large-v3", "float16"), lambda model: model)
    keeper.execute(("medium", "int8_float16"), lambda model: model)
    assert loads == [("large-v3", "float16"), ("medium", "int8_float16")]
