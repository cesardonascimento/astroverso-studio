import httpx
import pytest
from sqlalchemy import select

from app.lib.web_media import FindPageMedia, PageMediaNotFound
from app.models import Job, MediaItem, MediaState
from tests.test_acervo import acervo  # noqa: F401

CLIP_PAGE = """<html><head><meta property="og:type" content="video.other">
<meta property="og:image" content="https://cdn.site/thumbs/gato.jpg"></head>
<body><video controls poster="https://cdn.site/thumbs/gato.jpg" src="/media/Gato-Chorando.mp4"></video></body></html>"""
SOURCE_PAGE = """<video><source src="https://cdn.site/aplausos.webm" type="video/webm"></video>"""
OG_VIDEO_PAGE = """<meta property="og:video:secure_url" content="https://cdn.site/og.mp4">"""
IMAGE_PAGE = """<meta property="og:type" content="article"><meta property="og:image" content="https://cdn.site/foto.png">"""
VIDEO_WITHOUT_FILE = """<meta property="og:type" content="video.other"><meta property="og:image" content="https://cdn.site/x.jpg">"""


def site(pages):
    def handler(request):
        if request.url.path.endswith(".mp3"):
            return httpx.Response(200, content=b"ID3", headers={"content-type": "audio/mpeg"})
        if request.url.path == "/sumiu":
            return httpx.Response(404)
        return httpx.Response(200, text=pages.get(request.url.path, "<html></html>"),
                              headers={"content-type": "text/html; charset=utf-8"})
    return httpx.Client(transport=httpx.MockTransport(handler))


PAGES = {"/clips/gato": CLIP_PAGE, "/clips/aplausos": SOURCE_PAGE, "/clips/og": OG_VIDEO_PAGE,
         "/fotos/1": IMAGE_PAGE, "/clips/sem-arquivo": VIDEO_WITHOUT_FILE}


def test_find_page_media_reads_tags_meta_and_direct_files():
    finder = FindPageMedia(site(PAGES))
    assert finder.execute("https://site.com/clips/gato") == "https://site.com/media/Gato-Chorando.mp4"
    assert finder.execute("https://site.com/clips/aplausos") == "https://cdn.site/aplausos.webm"
    assert finder.execute("https://site.com/clips/og") == "https://cdn.site/og.mp4"
    assert finder.execute("https://site.com/fotos/1") == "https://cdn.site/foto.png"
    assert finder.execute("https://site.com/sons/chuva.mp3") == "https://site.com/sons/chuva.mp3"
    with pytest.raises(PageMediaNotFound, match="não achei"):
        finder.execute("https://site.com/clips/sem-arquivo")
    with pytest.raises(PageMediaNotFound, match="404"):
        finder.execute("https://site.com/sumiu")


@pytest.fixture
def pages(monkeypatch):
    monkeypatch.setattr("app.services.acervo.import_from_links.page_media", lambda: FindPageMedia(site(PAGES)))


def test_links_are_queued_into_the_open_folder(client, session, acervo, pages):
    links = "\n".join(["https://site.com/clips/gato", "", "https://site.com/clips/gato", "http://site.com/x",
                       "https://site.com/sumiu", "https://site.com/clips/aplausos", "https://site.com/fotos/1"])
    answer = client.post("/acervo/import-links", data={"path": "memes/reações", "links": links}).text
    assert answer.count("baixando:") == 3 and "3 na fila" in answer
    assert "precisa começar com https://" in answer and "respondeu 404" in answer
    assert 'addEventListener("hidden.bs.modal"' in answer
    items = {item.path: item for item in session.scalars(select(MediaItem))}
    assert set(items) == {"memes/reações/gato-chorando.mp4", "memes/reações/aplausos.webm",
                          "memes/reações/foto.png"}
    assert items["memes/reações/foto.png"].kind == "image"
    assert all(item.state == MediaState.PENDING for item in items.values())
    payloads = sorted(job.payload["url"] for job in session.scalars(select(Job)))
    assert payloads == ["https://cdn.site/aplausos.webm", "https://cdn.site/foto.png",
                        "https://site.com/media/Gato-Chorando.mp4"]
    again = client.post("/acervo/import-links", data={"path": "memes/reações", "links": "https://site.com/clips/gato"})
    assert "já no acervo: gato-chorando.mp4" in again.text
    assert len(session.scalars(select(Job)).all()) == 3
    folder = client.get("/acervo", params={"path": "memes/reações"}).text
    assert "baixando 3 arquivo(s)" in folder and 'hx-trigger="every 5s"' in folder
    assert "baixando 0" not in client.get("/acervo", params={"path": "memes"}).text
    ok = client.post("/acervo/import-links", data={"path": "memes", "links": "https://site.com/clips/og"}).text
    assert "setTimeout(reload" in ok


def test_links_modal_and_bad_folder(client, acervo, pages):
    page = client.get("/acervo", params={"path": "memes"}).text
    assert "Trazer por link" in page and 'hx-post="/acervo/import-links"' in page and "Links para memes" in page
    answer = client.post("/acervo/import-links", data={"path": "../fora", "links": "https://site.com/clips/gato"})
    assert "caminho inválido" in answer.text
