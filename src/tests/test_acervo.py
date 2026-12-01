import io
import uuid

import pytest

from app.config import settings
from app.dependencies import acervo_storage, webdav_connection
from app.lib.webdav import (DeleteFromWebdav, EnsureFolder, ListWebdavFolder, MoveOnWebdav, ReadWebdavFile,
                            UploadToWebdav)
from tests.markers import needs_webdav


@pytest.fixture(params=["s3", pytest.param("webdav", marks=needs_webdav)])
def acervo(request, monkeypatch):
    monkeypatch.setattr(settings(), "acervo_storage", request.param)
    monkeypatch.setattr(settings(), "acervo_dir", f"Studio/teste-acervo-{uuid.uuid4().hex[:8]}")
    if request.param == "s3":
        request.getfixturevalue("test_bucket")
    else:
        EnsureFolder(webdav_connection()).execute(settings().acervo_dir)
    yield request.param
    storage = acervo_storage()
    storage.delete.execute(storage.root)


def upload(client, path, *names):
    files = [("files", (name, io.BytesIO(f"conteudo de {name}".encode()), "video/mp4")) for name in names]
    return client.post("/acervo/upload", data={"path": path}, files=files, follow_redirects=False)


def test_folders_upload_preview_rename_and_delete(client, acervo):
    assert client.post("/acervo/folders", data={"path": "", "name": "memes"}).status_code == 200
    upload(client, "memes", "sim.mp4")
    assert "sim (2).mp4" in client.get(upload(client, "memes", "sim.mp4").headers["location"]).text

    page = client.get("/acervo", params={"path": "memes"}).text
    assert "sim.mp4" in page and "sim (2).mp4" in page and "<video" in page
    assert client.get("/acervo").text.count("memes") >= 1

    whole = client.get("/acervo/file", params={"path": "memes/sim.mp4"})
    assert whole.content == b"conteudo de sim.mp4" and whole.headers["content-type"] == "video/mp4"
    part = client.get("/acervo/file", params={"path": "memes/sim.mp4"}, headers={"Range": "bytes=0-7"})
    assert part.status_code == 206 and part.content == b"conteudo"

    client.post("/acervo/rename", data={"path": "memes/sim (2).mp4", "name": "aprovado.mp4"})
    client.post("/acervo/rename", data={"path": "memes", "name": "reacoes"})
    page = client.get("/acervo", params={"path": "reacoes"}).text
    assert "aprovado.mp4" in page and "sim (2).mp4" not in page
    assert client.get("/acervo/file", params={"path": "reacoes/aprovado.mp4"}).content == b"conteudo de sim.mp4"

    client.post("/acervo/delete", data={"path": "reacoes"})
    assert "reacoes" not in client.get("/acervo").text.split("breadcrumb")[-1]
    assert client.get("/acervo/file", params={"path": "reacoes/aprovado.mp4"}).status_code == 404


def test_rejects_paths_outside_and_name_clashes(client, acervo):
    client.post("/acervo/folders", data={"path": "", "name": "imagens"})
    assert "já existe imagens" in client.post("/acervo/folders", data={"path": "", "name": "imagens"}).text
    assert client.get("/acervo/file", params={"path": "../segredo"}).status_code == 404
    assert "caminho inválido" in client.get("/acervo", params={"path": "a/../.."}).text
    assert "não pode ser apagada" in client.post("/acervo/delete", data={"path": ""}).text
    assert "imagens" in client.get("/acervo").text


def test_webdav_storage_without_url_shows_warning(client, monkeypatch):
    monkeypatch.setattr(settings(), "acervo_storage", "webdav")
    monkeypatch.setattr(settings(), "webdav_url", "")
    assert "WEBDAV_URL está vazio" in client.get("/acervo").text


@needs_webdav
def test_webdav_lib_lists_reads_moves_and_deletes():
    connection = webdav_connection()
    base = f"Studio/teste-{uuid.uuid4().hex[:8]}"
    EnsureFolder(connection).execute(f"{base}/pasta com espaço")
    UploadToWebdav(connection).execute(io.BytesIO(b"0123456789"), f"{base}/pasta com espaço/a b.txt", "text/plain")
    entries = {entry.name: entry for entry in ListWebdavFolder(connection).execute(base)}
    assert entries["pasta com espaço"].folder
    inner = ListWebdavFolder(connection).execute(f"{base}/pasta com espaço")
    assert [(entry.name, entry.size, entry.folder) for entry in inner] == [("a b.txt", 10, False)]
    stream = ReadWebdavFile(connection).execute(f"{base}/pasta com espaço/a b.txt", "bytes=2-4")
    assert b"".join(stream.chunks) == b"234" and stream.total_size == 10
    MoveOnWebdav(connection).execute(f"{base}/pasta com espaço", f"{base}/nova")
    assert [entry.name for entry in ListWebdavFolder(connection).execute(base)] == ["nova"]
    DeleteFromWebdav(connection).execute(base)
    assert ListWebdavFolder(connection).execute(base) == []
