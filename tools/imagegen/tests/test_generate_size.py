from imagegen_service.generate_image import fit_size


def test_sizes_are_multiples_of_16_and_capped():
    assert fit_size(1344, 768) == (1344, 768)
    assert fit_size(3840, 2160) == (1536, 864)
    assert all(side % 16 == 0 for side in fit_size(1000, 333))
