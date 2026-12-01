import io
import subprocess
import uuid

import pytest
from sqlalchemy import select

from app.config import settings
from app.services.settings import studio_settings
from app.dependencies import acervo_storage, webdav_connection
from app.ai.claude import ClaudeUsage, StructuredResult
from app.lib.media import Word
from app.lib.webdav import (DeleteFromWebdav, EnsureFolder, ListWebdavFolder, MoveOnWebdav, ReadWebdavFile,
                            UploadToWebdav)
from app.models import Job, LlmCall, MediaItem
from app.services.acervo import MediaDescription, MomentsOutput
from app.worker import ClaimJob, RunJob
from tests.markers import needs_webdav


@pytest.fixture(params=["s3", pytest.param("webdav", marks=needs_webdav)])
def acervo(request, monkeypatch):
    monkeypatch.setattr(studio_settings(), "acervo_storage", request.param)
    monkeypatch.setattr(studio_settings(), "acervo_dir", f"Studio/teste-acervo-{uuid.uuid4().hex[:8]}")
    if request.param == "s3":
        request.getfixturevalue("test_bucket")
    else:
        EnsureFolder(webdav_connection()).execute(studio_settings().acervo_dir)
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
    monkeypatch.setattr(studio_settings(), "acervo_storage", "webdav")
    monkeypatch.setattr(studio_settings(), "webdav_url", "")
    assert "endereço do WebDAV está vazio" in client.get("/acervo").text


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


class FakeDescriber:
    def __init__(self):
        self.calls = []

    def execute(self, system, user, output, web_search=None, images=None):
        self.calls.append((system, user, images or []))
        if output is MomentsOutput:
            value = MomentsOutput.model_validate({"moments": [
                {"start": 40, "end": 200, "title": "Final", "description": "Fim.", "tags": ["Fim"]},
                {"start": 0, "end": 40, "title": "Começo", "description": "Abertura.", "tags": ["abertura"]},
                {"start": 50, "end": 50.5, "title": "Piscada", "description": "", "tags": []}]})
            return StructuredResult(value, ClaudeUsage("claude-haiku-5-5", 3000, 200))
        value = MediaDescription(title="Homem gritando NÃO", description="Reação de desespero.",
                                 tags=["Decepção", "reação", "reação "])
        return StructuredResult(value, ClaudeUsage("claude-haiku-5-5", 2000, 100))


class FakeWhisper:
    def execute(self, audio, language):
        return [Word("não", 0.1, 0.5), Word("acredito", 0.5, 1.0)]


@pytest.fixture
def describer(monkeypatch):
    fake = FakeDescriber()
    monkeypatch.setattr("app.services.acervo.describe_media_item.acervo_describer", lambda: fake)
    monkeypatch.setattr("app.services.acervo.find_moments.acervo_describer", lambda: fake)
    monkeypatch.setattr("app.services.acervo.describe_media_item.transcribe_audio", lambda: FakeWhisper())
    return fake


def media_file(tmp_path, name, args):
    path = tmp_path / name
    subprocess.run(["ffmpeg", "-y", "-v", "error", *args, str(path)], check=True)
    return path


def run_jobs(session, database_url, tmp_path):
    while job := ClaimJob(session).execute(settings().instance_name):
        session.commit()
        RunJob(database_url, tmp_path).execute(job.id)
    session.expire_all()


def send(client, path, *files):
    payload = [("files", (file.name, file.open("rb"), "application/octet-stream")) for file in files]
    return client.post("/acervo/upload", data={"path": path}, files=payload)


def test_upload_fills_details_with_frames_and_speech(client, session, database_url, acervo, describer, tmp_path):
    video = media_file(tmp_path, "grito.mp4", ["-f", "lavfi", "-i", "testsrc=size=320x568:duration=2:rate=10",
                                               "-f", "lavfi", "-i", "sine=duration=2", "-shortest", "-pix_fmt",
                                               "yuv420p"])
    image = media_file(tmp_path, "foto.png", ["-f", "lavfi", "-i", "testsrc=size=640x360", "-frames:v", "1"])
    client.post("/acervo/folders", data={"path": "", "name": "memes"})
    send(client, "memes", video, image)
    assert "descrevendo" in client.get("/acervo", params={"path": "memes"}).text

    run_jobs(session, database_url, tmp_path / "work")
    items = {item.path: item for item in session.scalars(select(MediaItem))}
    clip, photo = items["memes/grito.mp4"], items["memes/foto.png"]
    assert clip.state == "DONE" and clip.title == "Homem gritando NÃO" and clip.tags == ["decepção", "reação"]
    assert clip.transcript == "não acredito" and clip.width == 320 and round(clip.duration) == 2
    assert photo.duration is None and photo.transcript == "" and photo.width == 640
    calls = {user.split("Arquivo: ")[1].split("\n")[0]: (user, images) for _, user, images in describer.calls}
    assert len(calls["memes/grito.mp4"][1]) == 4 and "Fala transcrita: não acredito" in calls["memes/grito.mp4"][0]
    assert len(calls["memes/foto.png"][1]) == 1
    assert session.scalars(select(LlmCall)).all()[0].media_item_id is not None and clip.cost_usd > 0
    assert not (tmp_path / "work" / "acervo" / str(clip.id)).exists()

    page = client.get("/acervo", params={"path": "memes"}).text
    assert "Homem gritando NÃO" in page and "decepção" in page and "sem ficha" not in page


def test_edit_rename_and_delete_keep_details_in_sync(client, session, acervo, describer, tmp_path):
    storage = acervo_storage()
    storage.make_folder.execute(f"{storage.root}/sons")
    storage.upload_file.execute(io.BytesIO(b"x"), f"{storage.root}/sons/boom.mp3", "audio/mpeg")
    page = client.get("/acervo", params={"path": "sons"}).text
    assert "sem ficha" in page and "1 sem ficha" in page

    client.post("/acervo/item", data={"path": "sons/boom.mp3", "title": "Explosão", "description": "Grande.",
                                      "tags": "explosão, Efeito,efeito"})
    item = session.scalars(select(MediaItem)).one()
    assert (item.title, item.tags, item.state, item.kind) == ("Explosão", ["efeito", "explosão"], "DONE", "audio")
    assert "Explosão" in client.get("/acervo/item", params={"path": "sons/boom.mp3"}).text

    client.post("/acervo/rename", data={"path": "sons", "name": "efeitos"})
    session.expire_all()
    assert session.scalars(select(MediaItem)).one().path == "efeitos/boom.mp3"

    client.post("/acervo/describe", data={"path": "efeitos"})
    assert session.scalars(select(Job)).all() == []
    client.post("/acervo/item/describe", data={"path": "efeitos/boom.mp3"})
    session.expire_all()
    assert session.scalars(select(MediaItem)).one().state == "PENDING" and len(session.scalars(select(Job)).all()) == 1

    client.post("/acervo/delete", data={"path": "efeitos"})
    session.expire_all()
    assert session.scalars(select(MediaItem)).all() == [] and session.scalars(select(Job)).all() == []


def test_describe_button_queues_only_files_without_details(client, session, acervo):
    storage = acervo_storage()
    storage.make_folder.execute(f"{storage.root}/imagens")
    for name in ("a.png", "b.jpg", "notas.txt"):
        storage.upload_file.execute(io.BytesIO(b"x"), f"{storage.root}/imagens/{name}", "image/png")
    client.post("/acervo/item", data={"path": "imagens/a.png", "title": "A", "description": "", "tags": ""})
    assert "1 ficha(s) na fila" in client.post("/acervo/describe", data={"path": "imagens"}).text
    assert [item.path for item in session.scalars(select(MediaItem).where(MediaItem.state == "PENDING"))] == [
        "imagens/b.jpg"]


def long_video(tmp_path, seconds):
    return media_file(tmp_path, "gameplay.mp4", ["-f", "lavfi", "-i", f"testsrc=size=160x90:duration={seconds}:rate=2",
                                                 "-pix_fmt", "yuv420p"])


def moments_calls(describer):
    return [(user, images) for system, user, images in describer.calls if "Intervalo entre quadros" in user]


def test_short_long_videos_get_moments_automatically(client, session, database_url, acervo, describer, tmp_path):
    client.post("/acervo/folders", data={"path": "", "name": "gameplay"})
    send(client, "gameplay", long_video(tmp_path, 90))
    run_jobs(session, database_url, tmp_path / "work")
    item = session.scalars(select(MediaItem)).one()
    assert [(moment["start"], moment["end"], moment["title"]) for moment in item.moments] == [
        (0, 40, "Começo"), (40, 90, "Final")]
    assert item.moments[1]["tags"] == ["fim"]
    (user, sheets), = moments_calls(describer)
    assert len(sheets) == 2 and "Intervalo entre quadros: 5.0 s" in user and "Homem gritando" in user
    assert len(session.scalars(select(LlmCall)).all()) == 2
    page = client.get("/acervo/item", params={"path": "gameplay/gameplay.mp4"}).text
    assert "Começo" in page and "Marcar de novo" in page and "2 momentos" in client.get(
        "/acervo", params={"path": "gameplay"}).text


def test_long_videos_get_moments_only_on_request(client, session, database_url, acervo, describer, tmp_path,
                                                 monkeypatch):
    monkeypatch.setattr("app.services.acervo.describe_media_item.AUTOMATIC_MAX_SECONDS", 80)
    client.post("/acervo/folders", data={"path": "", "name": "gameplay"})
    send(client, "gameplay", long_video(tmp_path, 90))
    run_jobs(session, database_url, tmp_path / "work")
    item = session.scalars(select(MediaItem)).one()
    assert item.moments == [] and moments_calls(describer) == []
    assert "Marcar momentos" in client.get("/acervo/item", params={"path": "gameplay/gameplay.mp4"}).text

    client.post("/acervo/item/moments", data={"path": "gameplay/gameplay.mp4"})
    session.expire_all()
    assert session.scalars(select(MediaItem)).one().state == "PENDING"
    run_jobs(session, database_url, tmp_path / "work")
    item = session.scalars(select(MediaItem)).one()
    assert item.state == "DONE" and len(item.moments) == 2 and item.title == "Homem gritando NÃO"

    client.post("/acervo/item/describe", data={"path": "gameplay/gameplay.mp4"})
    run_jobs(session, database_url, tmp_path / "work")
    assert len(session.scalars(select(MediaItem)).one().moments) == 2


def test_moments_refused_for_short_or_undescribed_files(client, session, acervo):
    client.post("/acervo/item", data={"path": "memes/curto.mp4", "title": "Curto", "description": "", "tags": ""})
    assert "só vídeos com mais de 60 s" in client.post("/acervo/item/moments", data={"path": "memes/curto.mp4"}).text
    assert "descreva o arquivo" in client.post("/acervo/item/moments", data={"path": "memes/outro.mp4"}).text
    assert session.scalars(select(Job)).all() == []
