from segment_service.resolve_model import ResolveSegmentModel


def test_picks_the_large_pair_on_a_big_card_and_bfloat16_on_ampere_or_newer():
    choice = ResolveSegmentModel().execute("auto", 12000, (12, 0))
    assert (choice.model, choice.device, choice.precision, choice.needed_mb) == ("large", "cuda", "bfloat16", 4000)
    assert choice.detector.endswith("Florence-2-large") and choice.segmenter.endswith("sam2.1-hiera-large")
    assert ResolveSegmentModel().execute("auto", 3000, (7, 5)).precision == "float16"
    assert ResolveSegmentModel().execute("auto", 3000, (7, 5)).model == "base"


def test_cpu_when_there_is_no_card_or_it_is_too_small():
    assert ResolveSegmentModel().execute("auto", None, None).device == "cpu"
    small = ResolveSegmentModel().execute("auto", 1000, (8, 6))
    assert (small.model, small.device, small.precision) == ("base", "cpu", "float32")
    assert ResolveSegmentModel().execute("cpu", 12000, (12, 0)).device == "cpu"
    assert ResolveSegmentModel().execute("cuda", 1000, (8, 6)).device == "cuda"
