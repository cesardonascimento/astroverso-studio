import io
import json
import shutil

import pytest
from PIL import Image
from sqlalchemy import select

from app.lib.media_providers import SearchProvider
from app.models import Job, MediaItem, MediaState
from app.services.acervo import AcervoQuery, SearchAcervo
from app.services.media_providers import ProviderForm, SaveMediaProvider
from tests.test_acervo import acervo, describer, media_file, run_jobs  # noqa: F401
from tests.test_media_providers import IMAGE_KIND, VIDEO_KIND, fake_api


def add(session, path, kind="video", state=MediaState.DONE, **fields):
    defaults = {"title": "", "description": "", "tags": [], "moments": [], "width": 1080, "height": 1920,
                "duration": 5.0, "size": 100}
    item = MediaItem(path=path, kind=kind, state=state, **{**defaults, **fields})
    session.add(item)
    session.flush()
    return item


@pytest.fixture
def library(session):
    add(session, "memes/explosao.mp4", title="Explosão enorme", tags=["explosões", "ação"])
    add(session, "memes/gato.mp4", title="Gato decepcionado", tags=["meme", "gato", "decepção"])
    add(session, "memes/careca.mp4", title="Homem careca", description="Meme de decepção com tela verde",
        tags=["meme", "decepção"], width=1920, height=1080, duration=30.0)
    add(session, "gameplay/chefe.mp4", title="Gameplay longo", duration=600.0, width=1920, height=1080,
        moments=[{"start": 0, "end": 60, "title": "Menu", "description": "Tela inicial", "tags": []},
                 {"start": 130, "end": 190, "title": "Luta com o chefe", "description": "Batalha final",
                  "tags": ["chefe", "luta"]}])
    add(session, "imagens/praia.jpg", kind="image", title="Praia", tags=["praia", "verão"], duration=None,
        width=1000, height=1000)
    add(session, "memes/pendente.mp4", state=MediaState.PENDING, title="Explosão pendente")
    session.commit()


def found(session, text, **filters):
    return [hit.item.path for hit in SearchAcervo(session).execute(AcervoQuery(text, **filters))]


def test_search_ignores_accents_and_plurals_and_skips_pending(session, library):
    assert found(session, "explosao") == ["memes/explosao.mp4"]
    assert found(session, "reacao decepcionada") == []
    assert set(found(session, "decepção")) == {"memes/gato.mp4", "memes/careca.mp4"}
    assert found(session, '"tela verde"') == ["memes/careca.mp4"]
    assert found(session, "meme -gato") == ["memes/careca.mp4"]
    assert found(session, "  ") == []


def test_search_filters(session, library):
    assert found(session, "decepção", orientation="vertical") == ["memes/gato.mp4"]
    assert found(session, "decepção", duration="medium") == ["memes/careca.mp4"]
    assert found(session, "praia", kind="image", orientation="square") == ["imagens/praia.jpg"]
    assert found(session, "praia", kind="video") == []
    assert found(session, "decepção", folder="gameplay") == []
    assert found(session, "chefe", folder="gameplay", duration="long") == ["gameplay/chefe.mp4"]


def test_search_returns_matching_moments(session, library):
    [hit] = SearchAcervo(session).execute(AcervoQuery("batalha"))
    assert [(moment["index"], moment["title"]) for moment in hit.moments] == [(1, "Luta com o chefe")]


def test_search_page_shows_hits_folders_and_moment_links(client, session, library, acervo):
    page = client.get("/acervo", params={"q": "chefe"}).text
    assert "Gameplay longo" in page and "Limpar busca" in page and "/acervo?path=gameplay" in page
    assert "/acervo/item?path=gameplay/chefe.mp4&t=130" in page and "Luta com o chefe" in page
    assert 'id="preview-gameplay/chefe.mp4" data-src="/acervo/file?path=gameplay/chefe.mp4#t=0.1"' in page
    assert "js/lazy-videos.js" in page
    page = client.get("/acervo", params={"q": "chefe", "path": "memes"}).text
    assert "Nada no acervo" in page
    page = client.get("/acervo", params={"q": "chefe", "path": "memes", "scope": "all"}).text
    assert "Gameplay longo" in page
    assert "#t=130" in client.get("/acervo/item", params={"path": "gameplay/chefe.mp4", "t": 130}).text


def test_search_keeps_the_chosen_tab(client, library, acervo):
    page = client.get("/acervo", params={"q": "chefe"}).text
    assert 'id="search-tab" value="acervo"' in page and 'hx-trigger="click once"' in page
    page = client.get("/acervo", params={"q": "chefe", "tab": "providers"}).text
    assert 'id="search-tab" value="providers"' in page and 'hx-trigger="load"' in page
    assert 'class="tab-pane active show" id="found-providers"' in page
    assert 'id="search-tab" value="acervo"' in client.get("/acervo", params={"q": "chefe", "tab": "x"}).text


@pytest.fixture
def provider(session, monkeypatch):
    seen = []
    monkeypatch.setattr("app.services.acervo.search_media_providers.search_provider",
                        lambda: SearchProvider(fake_api(seen)))
    saved = SaveMediaProvider(session).execute(ProviderForm(
        "Banco Livre", "chave-de-teste-4321", "header", "Authorization", "{key}",
        json.dumps({"video": VIDEO_KIND, "image": IMAGE_KIND})))
    session.commit()
    return saved


class FakeDownload:
    def __init__(self, source):
        self.source = source
        self.urls = []

    def execute(self, url, target):
        self.urls.append(url)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(self.source, target)
        return target


def test_provider_tab_brings_files_into_the_acervo(client, session, database_url, acervo, describer, provider,
                                                   tmp_path, monkeypatch):
    page = client.get("/acervo/providers", params={"q": "mar azul", "kind": "video"}).text
    assert "Banco Livre" in page and "Trazer para o acervo" in page and "https://site/101-hd.mp4" in page
    assert '<video class="card-img-top acervo-preview" src="https://site/101-sd.mp4"' in page
    assert "por Ana Lima" in page and 'href="https://site/v/101"' in page
    data = {"provider_id": provider.id, "kind": "video", "hit_id": "101",
            "download_url": "https://site/101-hd.mp4", "query": "mar azul"}
    answer = client.post("/acervo/import", data=data).text
    assert "trazendo para Banco Livre/mar azul" in answer
    item = session.scalars(select(MediaItem)).one()
    assert (item.path, item.state) == ("Banco Livre/mar azul/banco-livre-101.mp4", MediaState.PENDING)
    assert session.scalars(select(Job)).one().payload == {"url": "https://site/101-hd.mp4"}
    client.post("/acervo/import", data={**data, "query": "outra busca"})
    assert len(session.scalars(select(MediaItem)).all()) == 1
    assert "já no acervo" in client.get("/acervo/providers", params={"q": "mar", "kind": "video"}).text

    download = FakeDownload(media_file(tmp_path, "fonte.mp4", ["-f", "lavfi", "-i", "testsrc=size=320x240:rate=10",
                                                               "-t", "2", "-pix_fmt", "yuv420p"]))
    monkeypatch.setattr("app.services.acervo.import_media_file.download_media", lambda: download)
    run_jobs(session, database_url, tmp_path)
    item = session.scalars(select(MediaItem)).one()
    assert download.urls == ["https://site/101-hd.mp4"]
    assert item.state == MediaState.DONE and item.title == "Homem gritando NÃO"
    listing = client.get("/acervo", params={"path": "Banco Livre/mar azul"}).text
    assert "banco-livre-101.mp4" in listing


def test_provider_tab_without_providers_and_bad_imports(client, session, provider):
    assert "Nenhum banco de mídia" in client.get("/acervo/providers", params={"q": "mar", "kind": "audio"}).text
    answer = client.post("/acervo/import", data={"provider_id": provider.id, "kind": "video", "hit_id": "1",
                                                 "download_url": "file:///etc/passwd", "query": "x"}).text
    assert "link de download inválido" in answer
    assert session.scalars(select(MediaItem)).all() == []


def test_thumb_material_comes_from_the_acervo_then_from_the_banks(session, acervo, provider, tmp_path, monkeypatch):

    from app.services.acervo.resolve_material import ResolveMaterial

    picture = tmp_path / "foto.jpg"
    Image.new("RGB", (64, 36), "#3366FF").save(picture)
    download = FakeDownload(picture)
    monkeypatch.setattr("app.services.acervo.import_media_file.download_media", lambda: download)
    resolver = ResolveMaterial(session, tmp_path / "work")
    assert resolver.execute("", tmp_path / "a") is None
    found = resolver.execute("praia tropical", tmp_path / "b")
    assert found.origin == "Banco Livre" and found.image.size == (64, 36)
    assert found.path.startswith("Banco Livre/praia tropical/") and len(download.urls) == 1
    again = resolver.execute("praia tropical", tmp_path / "c")
    assert again.path == found.path and len(download.urls) == 1
    item = session.scalars(select(MediaItem).where(MediaItem.path == found.path)).one()
    item.state, item.title = MediaState.DONE, "Praia tropical ao pôr do sol"
    session.flush()
    assert resolver.execute("praia", tmp_path / "d").origin == "acervo" and len(download.urls) == 1


def test_checked_material_uses_the_english_query_and_skips_wrong_images(session, acervo, provider, tmp_path,
                                                                        monkeypatch):
    from app.services.acervo.resolve_material import ResolveMaterial

    picture = tmp_path / "foto.jpg"
    Image.new("RGB", (64, 36), "#3366FF").save(picture)
    download = FakeDownload(picture)
    monkeypatch.setattr("app.services.acervo.import_media_file.download_media", lambda: download)
    monkeypatch.setattr("app.services.acervo.resolve_material.download_media", lambda: download)
    seen = []

    def refuse(candidates):
        seen.append([(candidate.origin, candidate.description) for candidate in candidates])
        return None

    resolver = ResolveMaterial(session, tmp_path / "work")
    assert resolver.execute("console portátil", tmp_path / "a", "handheld game console", refuse) is None
    assert seen == [[("Banco Livre", "rain, window")]] and download.urls == ["https://site/7.jpg"]
    assert session.scalars(select(MediaItem)).all() == []
    found = resolver.execute("console portátil", tmp_path / "b", "handheld game console", lambda candidates: 0)
    assert found.origin == "Banco Livre" and found.path.startswith("Banco Livre/console port")
    assert download.urls[-1] == "https://site/7-big.jpg"


class FakeSegmenter:
    def __init__(self, found=True):
        self.found = found
        self.queries = []

    def execute(self, image, query):
        self.queries.append(query)
        return Image.new("RGBA", (10, 8), (255, 0, 0, 255)) if self.found else None


def test_object_cutouts_are_kept_in_the_acervo_next_to_the_original(session, acervo, tmp_path):
    from app.services.acervo.cut_out_object import CutOutObject
    from app.services.acervo.resolve_material import ResolvedMaterial

    photo = ResolvedMaterial(Image.new("RGB", (64, 36), "#3366FF"), "fotos/mesa.jpg", "acervo")
    segmenter = FakeSegmenter()
    cut = CutOutObject(session, segmenter).execute(photo, "red phone", tmp_path / "a")
    assert cut.path == "fotos/mesa-recorte-red-phone.png" and cut.image.size == (10, 8)
    item = session.scalars(select(MediaItem).where(MediaItem.path == cut.path)).one()
    assert item.state == MediaState.DONE and "recorte" in item.tags
    again = CutOutObject(session, segmenter).execute(photo, "red phone", tmp_path / "b")
    assert again.image.size == (10, 8) and segmenter.queries == ["red phone"]
    transparent = ResolvedMaterial(Image.new("RGBA", (5, 5), (0, 0, 0, 0)), "fotos/x.png", "acervo")
    assert CutOutObject(session, segmenter).execute(transparent, "x", tmp_path / "c") is transparent
    assert CutOutObject(session, FakeSegmenter(found=False)).execute(photo, "dog", tmp_path / "d") is None


def test_segment_client_maps_the_tool_answers():
    import httpx

    from app.ai.segment import SegmentObjects
    from app.lib.tools import GpuBusy

    def tool(status):
        def handler(request):
            assert request.url.path == "/segment" and b"red ball" in request.content
            if status == 200:
                buffer = io.BytesIO()
                Image.new("RGBA", (4, 3)).save(buffer, "PNG")
                return httpx.Response(200, content=buffer.getvalue())
            return httpx.Response(status, json={"detail": "GPU ocupada"})
        return SegmentObjects("http://segment", transport=httpx.MockTransport(handler))

    picture = Image.new("RGB", (8, 8))
    assert tool(200).execute(picture, "red ball").size == (4, 3)
    assert tool(404).execute(picture, "red ball") is None and tool(422).execute(picture, "red ball") is None
    with pytest.raises(GpuBusy):
        tool(409).execute(picture, "red ball")


def test_missing_material_is_generated_once_into_the_acervo(session, acervo, tmp_path):
    from app.services.acervo.generate_material import AI_TAG, GenerateMaterial

    class Generator:
        key = "z-image"
        label = "Z-Image-Turbo"
        prompts = []

        def execute(self, prompt, seed):
            self.prompts.append(prompt)
            return Image.new("RGB", (64, 36), "#AA5500")

    generator = Generator()
    made = GenerateMaterial(session, generator).execute("mesa de madeira", "Photo of a wooden table", tmp_path / "a")
    assert made.path.startswith("gerado/mesa-de-madeira/mesa-de-madeira-z-image-") and made.origin == AI_TAG
    assert "No people" in generator.prompts[0]
    item = session.scalars(select(MediaItem).where(MediaItem.path == made.path)).one()
    assert AI_TAG in item.tags and "Photo of a wooden table" in item.description and "Z-Image" in item.description
    again = GenerateMaterial(session, generator).execute("mesa de madeira", "Photo of a wooden table", tmp_path / "b")
    assert again.path == made.path and again.image.size == (64, 36) and len(generator.prompts) == 1
    assert GenerateMaterial(session, generator).execute("mesa", "", tmp_path / "c") is None
