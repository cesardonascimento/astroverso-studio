from io import BytesIO

import pytest
from PIL import Image

from app.algorithms.thumbnails import THUMBNAIL_ALGORITHMS, ThumbnailMaterial, get_thumbnail_algorithm
from app.algorithms.thumbnails.shared import BuildHeadline, ThumbnailLook
from app.algorithms.thumbnails.shared.sample_material import SampleMaterial
from app.lib.thumbnail import (FULL, Box, Canvas, ComposeThumbnail, DrawSilhouette, EncodeJpeg, FitText, PictureLayer,
                               TextLayer)
from app.services.catalog import GetThumbnailFont, ListThumbnailFonts, ListThumbnailStyles

FONT = GetThumbnailFont().execute("Anton").path


def look_for(style) -> ThumbnailLook:
    return ThumbnailLook(style=style, font=FONT, text_color="#FFFFFF", highlight_color="#FFE500",
                         accent_color="#E62117", outline_color="#000000", logo_position="inferior-direito",
                         logo=Image.new("RGBA", (100, 100), "#00FF00"))


def test_fonts_are_listed_by_family_name():
    assert {"Anton", "Bebas Neue", "Archivo Black"} <= {font.name for font in ListThumbnailFonts().execute()}


def test_text_grows_to_fill_the_box_and_wraps_when_needed():
    short = FitText().execute(["OI"], FONT, 600, 300, 3)
    long = FitText().execute("ISSO MUDOU TUDO PARA SEMPRE".split(), FONT, 600, 300, 3)
    assert short.font.size > long.font.size
    assert len(long.lines) > 1 and long.line_height * len(long.lines) <= 300
    assert all(long.font.getlength(" ".join("ISSO MUDOU TUDO PARA SEMPRE".split()[index] for index in line)) <= 600
               for line in long.lines)


def test_headline_marks_starred_words_and_follows_uppercase():
    style = next(style for style in ListThumbnailStyles().execute() if style.id == "rosto-texto")
    layer = BuildHeadline().execute(look_for(style), "isso muda *tudo*", Box(0, 0, 0.5, 1))
    assert (layer.words, layer.highlighted) == (["ISSO", "MUDA", "TUDO"], {2})


def test_compose_paints_background_person_text_and_keeps_the_size():
    person = DrawSilhouette().execute(300, 400, "#FFFFFF")
    layers = [PictureLayer(Image.new("RGB", (64, 36), "#0000FF"), FULL, blur=0.01),
              PictureLayer(person, Box(0.5, 0, 0.5, 1), fit="contain", horizontal="right", vertical="bottom",
                           outline=0.02, outline_color="#FF0000"),
              TextLayer(["OLHA", "ISSO"], FONT, Box(0.05, 0.1, 0.4, 0.8), highlighted={1})]
    image = ComposeThumbnail().execute(Canvas(640, 360), layers)
    assert image.size == (640, 360)
    assert image.getpixel((5, 5))[2] > 200
    colors = {image.getpixel((x, y)) for x in range(0, 320, 4) for y in range(0, 360, 4)}
    assert any(red > 200 and green > 200 and blue < 80 for red, green, blue in colors)


def test_jpeg_lowers_quality_to_fit_the_limit():
    noise = Image.effect_noise((800, 450), 40).convert("RGB")
    best = len(EncodeJpeg().execute(noise, 10**9))
    data = EncodeJpeg().execute(noise, best * 2 // 3)
    assert len(data) <= best * 2 // 3 and Image.open(BytesIO(data)).format == "JPEG"


@pytest.mark.parametrize("style", ListThumbnailStyles().execute(), ids=lambda style: style.id)
def test_every_style_renders_with_its_algorithm(style):
    look = look_for(style)
    for algorithm_id in style.algorithms:
        layers = get_thumbnail_algorithm(algorithm_id).layout().execute(look, SampleMaterial().execute(look))
        assert ComposeThumbnail().execute(Canvas(1280, 720), layers).size == (1280, 720)


def test_quadros_uses_real_frames_when_there_are_some():
    style = next(style for style in ListThumbnailStyles().execute() if style.id == "rosto-texto")
    frame = Image.new("RGB", (1920, 1080), "#00AA00")
    layers = THUMBNAIL_ALGORITHMS["quadros"].layout().execute(look_for(style), ThumbnailMaterial("oi", frames=[frame]))
    assert layers[0].image is frame and layers[0].blur > 0


def test_graphics_kit_draws_every_label_inside_its_box():
    from app.lib.thumbnail import LabelLayer

    for kind in ("badge", "tape", "counter", "news", "vs"):
        layer = LabelLayer(kind, "DIA 201" if kind != "vs" else "VS", FONT, Box(0.1, 0.1, 0.5, 0.2), tag="URGENTE")
        image = ComposeThumbnail().execute(Canvas(640, 360, "#000000"), [layer])
        assert image.getbbox() is not None
        assert image.crop((0, 0, 640, 20)).getextrema() == ((0, 0), (0, 0), (0, 0)) or kind == "tape"
    empty = ComposeThumbnail().execute(Canvas(64, 36), [LabelLayer("badge", " ", FONT, FULL)])
    assert empty.getextrema() == ((0, 0), (0, 0), (0, 0))


def test_highlight_survives_punctuation_after_the_star():
    style = next(style for style in ListThumbnailStyles().execute() if style.id == "rosto-texto")
    layer = BuildHeadline().execute(look_for(style), "vale *isso*?", Box(0, 0, 0.5, 1))
    assert (layer.words, layer.highlighted) == (["VALE", "ISSO?"], {1})


def test_finish_goes_under_the_text_and_checks_flag_small_low_contrast_text():
    from app.algorithms.thumbnails.shared.finish_layers import FinishLayers
    from app.lib.thumbnail import CheckLegibility, FinishLayer, GradientLayer, LabelLayer

    style = next(style for style in ListThumbnailStyles().execute() if style.id == "rosto-texto")
    text = BuildHeadline().execute(look_for(style), "isso", Box(0, 0, 0.5, 0.5))
    layers = FinishLayers().execute(look_for(style), [GradientLayer("#000000", "#111111"), text,
                                                       LabelLayer("badge", "X", FONT, FULL)])
    assert isinstance(layers[1], FinishLayer) and layers[2] is text
    ComposeThumbnail().execute(Canvas(320, 180), layers)
    canvas = Canvas(1280, 720)
    tiny = TextLayer(words="UM TEXTO LONGO DEMAIS PARA CABER AQUI".split(), font=FONT, box=Box(0, 0, 0.9, 0.05),
                     color="#222222", outline=0, max_lines=1)
    checks = {check.name: check for check in CheckLegibility().execute(canvas, [GradientLayer("#000000", "#000000"),
                                                                               tiny])}
    assert not checks["tamanho do texto"].ok and not checks["contraste do texto"].ok
    assert checks["fundo limpo"].ok and checks["área do texto"].ok
    good = BuildHeadline().execute(look_for(style), "isso muda *tudo*", Box(0, 0, 0.5, 1))
    assert all(check.ok for check in CheckLegibility().execute(canvas, [GradientLayer("#000000", "#222222"), good]))


def test_harmonize_sends_the_montage_without_text_and_draws_the_text_after(monkeypatch):
    from app.algorithms.thumbnails.shared import harmonize_layers
    from app.lib.thumbnail import GradientLayer

    sent = []

    class Editor:
        def execute(self, images, prompt, seed=0):
            sent.append((images[0].size, prompt))
            return Image.new("RGB", (64, 36), "#FF0000")

    class Upscaler:
        def execute(self, image):
            return image.resize((256, 144))

    monkeypatch.setattr(harmonize_layers, "harmonizing", lambda: True)
    monkeypatch.setattr(harmonize_layers, "image_editor", lambda: Editor())
    monkeypatch.setattr(harmonize_layers, "image_upscaler", lambda: Upscaler())
    style = next(style for style in ListThumbnailStyles().execute() if style.id == "rosto-texto")
    text = BuildHeadline().execute(look_for(style), "isso", Box(0, 0, 0.5, 0.5))
    canvas = Canvas(320, 180)
    layers, harmonized = harmonize_layers.HarmonizeLayers().execute(canvas, [GradientLayer("#000000", "#111111"), text])
    assert harmonized and sent[0][0] == (320, 180) and "Keep every face" in sent[0][1]
    assert isinstance(layers[0], PictureLayer) and layers[0].image.size == (320, 180) and layers[1] is text
    monkeypatch.setattr(harmonize_layers, "harmonizing", lambda: False)
    plain = [GradientLayer("#000000", "#111111"), text]
    assert harmonize_layers.HarmonizeLayers().execute(canvas, plain) == (plain, False)
