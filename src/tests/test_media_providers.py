import json

import httpx
import pytest
from sqlalchemy import select

from app.lib.media_providers import KindSpec, ProviderSearchFailed, ProviderSpec, SearchProvider, read_path
from app.models import MediaProvider
from app.services.media_providers import spec_of

PEXELS_LIKE = {"videos": [
    {"id": 101, "url": "https://site/v/101", "image": "https://site/101.jpg", "width": 3840, "height": 2160,
     "duration": 12, "video_files": [
         {"link": "https://site/101-sd.mp4", "width": 640, "height": 360},
         {"link": "https://site/101-4k.mp4", "width": 3840, "height": 2160},
         {"link": "https://site/101-hd.mp4", "width": 1920, "height": 1080}]},
    {"id": 102, "image": "https://site/102.jpg", "video_files": []}]}
PIXABAY_LIKE = {"hits": [{"id": 7, "tags": "rain, window", "webformatURL": "https://site/7.jpg",
                          "largeImageURL": "https://site/7-big.jpg", "imageWidth": 4000, "imageHeight": 3000}]}
VIDEO_KIND = {"url": "https://api.exemplo/videos?query={query}&page={page}&per_page={per_page}",
              "results": "videos", "id": "id", "download": "video_files[best].link", "preview": "image",
              "width": "width", "height": "height", "duration": "duration", "page": "url"}
IMAGE_KIND = {"url": "https://api.exemplo/?q={query}", "results": "hits", "id": "id",
              "download": "largeImageURL", "preview": "webformatURL", "title": "tags",
              "width": "imageWidth", "height": "imageHeight"}


def fake_api(seen: list[httpx.Request], status: int = 200):
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if status != 200:
            return httpx.Response(status, text="nope")
        body = PEXELS_LIKE if "/videos" in request.url.path else PIXABAY_LIKE
        return httpx.Response(200, json=body)
    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture
def api(monkeypatch):
    seen: list[httpx.Request] = []
    monkeypatch.setattr("app.services.media_providers.try_media_provider.search_provider",
                        lambda: SearchProvider(fake_api(seen)))
    return seen


def test_read_path_follows_keys_indexes_and_best():
    data = {"a": {"b": [{"c": 1}, {"c": 2}]}}
    assert read_path(data, "a.b[0].c") == 1
    assert read_path(data, "a.b[-1].c") == 2
    assert read_path(data, "a.b[first].c") == 1
    assert read_path(data, "a.x.c") is None
    assert read_path(data, "a.b[9].c") is None
    assert read_path(PEXELS_LIKE, "videos[0].video_files[best].link") == "https://site/101-hd.mp4"
    only_big = [{"link": "x", "width": 3840, "height": 2160}, {"link": "y", "width": 2560, "height": 1440}]
    assert read_path({"f": only_big}, "f[best].link") == "y"


def test_search_maps_fields_and_sends_key_in_header():
    seen = []
    spec = ProviderSpec("segredo", "header", "Authorization", "{key}", {"video": KindSpec(**VIDEO_KIND)})
    hits = SearchProvider(fake_api(seen)).execute(spec, "video", "chuva forte", page=2, per_page=5)
    assert len(hits) == 1
    hit = hits[0]
    assert (hit.id, hit.download, hit.preview, hit.width, hit.height, hit.duration, hit.page) == (
        "101", "https://site/101-hd.mp4", "https://site/101.jpg", 3840, 2160, 12.0, "https://site/v/101")
    assert seen[0].headers["Authorization"] == "segredo"
    assert seen[0].url.params["query"] == "chuva forte" and seen[0].url.params["page"] == "2"


def test_search_sends_key_in_query_and_reports_errors():
    seen = []
    spec = ProviderSpec("segredo", "query", "key", "{key}", {"image": KindSpec(**IMAGE_KIND)})
    hits = SearchProvider(fake_api(seen)).execute(spec, "image", "chuva")
    assert hits[0].title == "rain, window" and seen[0].url.params["key"] == "segredo"
    assert "Authorization" not in seen[0].headers
    with pytest.raises(ProviderSearchFailed, match="não busca video"):
        SearchProvider(fake_api(seen)).execute(spec, "video", "chuva")
    with pytest.raises(ProviderSearchFailed, match="chave recusada"):
        SearchProvider(fake_api(seen, 401)).execute(spec, "image", "chuva")
    wrong = ProviderSpec("k", "query", "key", "{key}", {"image": KindSpec(**{**IMAGE_KIND, "results": "nada"})})
    with pytest.raises(ProviderSearchFailed, match="lista de resultados"):
        SearchProvider(fake_api(seen)).execute(wrong, "image", "chuva")


def provider_data(**changes) -> dict:
    return {"name": "Exemplo", "api_key": "chave-de-teste-4321", "auth_in": "header", "auth_name": "Authorization",
            "auth_format": "{key}", "kinds": json.dumps({"video": VIDEO_KIND, "image": IMAGE_KIND}), "active": "on",
            **changes}


def test_create_encrypts_key_and_lists_on_settings(client, session):
    response = client.post("/settings/providers", data=provider_data(), follow_redirects=False)
    assert response.status_code == 303
    provider = session.scalars(select(MediaProvider)).one()
    assert provider.api_key != "chave-de-teste-4321" and spec_of(provider).key == "chave-de-teste-4321"
    assert provider.kinds["video"]["download"] == "video_files[best].link"
    page = client.get("/settings").text
    assert "Exemplo" in page and "vídeo" in page and "imagem" in page
    edit = client.get(f"/settings/providers/{provider.id}").text
    assert "chave-de-teste-4321" not in edit and "video_files[best].link" in edit


def test_update_keeps_key_when_blank_and_delete(client, session):
    client.post("/settings/providers", data=provider_data())
    provider = session.scalars(select(MediaProvider)).one()
    client.post(f"/settings/providers/{provider.id}",
                data=provider_data(name="Outro", api_key="", kinds=json.dumps({"image": IMAGE_KIND}), active=""))
    session.refresh(provider)
    assert (provider.name, provider.active, list(provider.kinds)) == ("Outro", False, ["image"])
    assert spec_of(provider).key == "chave-de-teste-4321"
    client.post(f"/settings/providers/{provider.id}/delete")
    assert session.scalars(select(MediaProvider)).all() == []


@pytest.mark.parametrize("changes, message", [
    ({"kinds": "{"}, "JSON válido"),
    ({"kinds": json.dumps({"gif": VIDEO_KIND})}, "Tipo desconhecido"),
    ({"kinds": json.dumps({"video": {**VIDEO_KIND, "download": ""}})}, "Falta em video: download"),
    ({"kinds": json.dumps({"video": {**VIDEO_KIND, "url": "https://x/?q=fixo"}})}, "{query}"),
    ({"kinds": json.dumps({"video": {**VIDEO_KIND, "extra": "x"}})}, "Campo desconhecido"),
    ({"auth_format": "Bearer"}, "{key}"),
    ({"api_key": ""}, "Falta a chave"),
    ({"name": " "}, "Dê um nome"),
])
def test_invalid_provider_is_explained(client, session, changes, message):
    response = client.post("/settings/providers", data=provider_data(**changes))
    assert response.status_code == 422 and message in response.text
    assert session.scalars(select(MediaProvider)).all() == []


def test_names_are_unique(client, session):
    client.post("/settings/providers", data=provider_data())
    response = client.post("/settings/providers", data=provider_data())
    assert response.status_code == 422 and "Já existe" in response.text


def test_try_search_uses_form_and_saved_key(client, session, api):
    page = client.post("/settings/providers/try", data={**provider_data(), "try_kind": "video", "try_query": "mar"}).text
    assert "1 resultados" in page and "https://site/101-hd.mp4" in page and "3840×2160" in page
    client.post("/settings/providers", data=provider_data())
    provider = session.scalars(select(MediaProvider)).one()
    page = client.post("/settings/providers/try", data={**provider_data(api_key=""), "provider_id": provider.id,
                                                        "try_kind": "image", "try_query": "chuva"}).text
    assert "rain, window" in page and api[-1].headers["Authorization"] == "chave-de-teste-4321"
    page = client.post("/settings/providers/try", data={**provider_data(kinds="{"), "try_kind": "video"}).text
    assert "JSON válido" in page
