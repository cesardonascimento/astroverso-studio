import io

import pytest
from PIL import Image

from app.models import Account
from app.services.catalog import GetNetwork, ListThumbnailStyles

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
STYLE = {"style": "rosto-texto", "text_color": "#ffffff", "highlight_color": "#00ff00", "accent_color": "#ff0000",
         "logo_position": "superior-esquerdo", "notes": "sempre uma pergunta"}


def create(client, network: str) -> int:
    response = client.post("/accounts", data={"network": network, "name": f"Canal {network}", "markets": ["BR"]},
                           follow_redirects=False)
    return int(response.headers["location"].rsplit("/", 1)[1])


@pytest.fixture
def channel(client, test_bucket) -> int:
    return create(client, "youtube")


def test_catalog_lists_the_styles_with_their_method():
    styles = {style.id: style for style in ListThumbnailStyles().execute()}
    assert {"rosto-texto", "antes-depois", "montagem"} <= styles.keys()
    assert styles["rosto-texto"].algorithms == ["quadros"] and styles["rosto-texto"].guidance
    assert styles["rosto-texto"].font == "Anton"
    assert "text_color" not in styles["rosto-texto"].layout and styles["rosto-texto"].layout["person_side"] == "right"


def test_youtube_has_the_official_thumbnail_spec():
    spec = GetNetwork().execute("youtube").thumbnail
    assert (spec.width, spec.height, spec.min_width) == (3840, 2160, 640) and "support.google.com" in spec.guidance
    assert GetNetwork().execute("tiktok").thumbnail is None


def test_only_networks_with_thumbnails_get_the_identity(client):
    youtube, tiktok = create(client, "youtube"), create(client, "tiktok")
    assert "Identidade das thumbs" in client.get(f"/accounts/{youtube}").text
    assert "Identidade das thumbs" not in client.get(f"/accounts/{tiktok}").text
    assert client.get(f"/accounts/{tiktok}/thumbnails").status_code == 404


def test_identity_saves_colors_logo_and_reference(client, session, channel):
    files = {"logo": ("logo.png", PNG, "image/png"), "reference": ("ref.png", PNG, "image/png")}
    response = client.post(f"/accounts/{channel}/thumbnails", data=STYLE, files=files, follow_redirects=False)
    assert response.status_code == 303

    saved = session.get(Account, channel).thumbnail_style
    assert (saved["style"], saved["highlight_color"], saved["logo_position"]) == (
        "rosto-texto", "#00FF00", "superior-esquerdo")
    assert saved["reference_key"] == f"thumbnails/channels/{channel}/reference.png"
    assert client.get(f"/accounts/{channel}/thumbnails/reference").content == PNG
    page = client.get(f"/accounts/{channel}").text
    assert "Rosto e texto · Anton" in page and "sempre uma pergunta" in page and "Canto superior esquerdo" in page


def test_identity_keeps_images_when_not_sent_and_removes_on_request(client, session, channel):
    client.post(f"/accounts/{channel}/thumbnails", data=STYLE, files={"logo": ("logo.png", PNG, "image/png")})
    client.post(f"/accounts/{channel}/thumbnails", data={**STYLE, "notes": "outra"})
    assert session.get(Account, channel).thumbnail_style.get("logo_key")

    client.post(f"/accounts/{channel}/thumbnails", data={**STYLE, "removed": ["logo"]})
    session.expire_all()
    assert "logo_key" not in session.get(Account, channel).thumbnail_style
    assert client.get(f"/accounts/{channel}/thumbnails/logo").status_code == 404


def test_empty_colors_fall_back_to_the_style(client, session, channel):
    client.post(f"/accounts/{channel}/thumbnails", data={"style": "antes-depois", "logo_position": "inferior-direito"})
    assert session.get(Account, channel).thumbnail_style["highlight_color"] == "#00E676"


def test_invalid_identity_is_refused(client, session, channel):
    assert client.post(f"/accounts/{channel}/thumbnails", data={**STYLE, "style": "nenhum"}).status_code == 422
    assert client.post(f"/accounts/{channel}/thumbnails", data={**STYLE, "accent_color": "vermelho"}).status_code == 422
    refused = client.post(f"/accounts/{channel}/thumbnails", data=STYLE,
                          files={"logo": ("logo.gif", b"GIF89a", "image/gif")})
    assert refused.status_code == 422 and "PNG, JPG ou WebP" in refused.text
    assert session.get(Account, channel).thumbnail_style == {}


def test_identity_saves_a_known_font_and_refuses_an_unknown_one(client, session, channel):
    client.post(f"/accounts/{channel}/thumbnails", data={**STYLE, "font": "Bebas Neue"})
    assert session.get(Account, channel).thumbnail_style["font"] == "Bebas Neue"
    assert client.post(f"/accounts/{channel}/thumbnails", data={**STYLE, "font": "Comic Sans"}).status_code == 422


def test_preview_renders_the_saved_identity_with_the_logo(client, channel):
    assert client.get(f"/accounts/{channel}/thumbnails/preview.jpg").status_code == 404
    client.post(f"/accounts/{channel}/thumbnails", data=STYLE, files={"logo": ("logo.png", logo_png(), "image/png")})
    response = client.get(f"/accounts/{channel}/thumbnails/preview.jpg")
    assert response.status_code == 200 and response.headers["content-type"] == "image/jpeg"
    assert Image.open(io.BytesIO(response.content)).size == (1280, 720)
    assert "/thumbnails/preview.jpg" in client.get(f"/accounts/{channel}").text


def logo_png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGBA", (200, 200), "#FF0000").save(buffer, "PNG")
    return buffer.getvalue()
