from imagegen_service.resolve_model import ResolveImagegenModel


def test_needs_a_big_enough_card_and_picks_fp4_on_blackwell():
    assert not ResolveImagegenModel().execute(None, None).ready
    assert not ResolveImagegenModel().execute(8000, (8, 9)).ready
    choice = ResolveImagegenModel().execute(12227, (12, 0))
    assert (choice.ready, choice.precision, choice.offload) == (True, "fp4", "sequential")
    assert "svdq-fp4_r128" in choice.edit_model and "8steps" in choice.edit_model
    big = ResolveImagegenModel().execute(24576, (8, 9))
    assert (big.precision, big.offload) == ("int4", "model")
