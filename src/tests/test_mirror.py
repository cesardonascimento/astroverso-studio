import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from app.config import settings
from app.dependencies import storage_client
from app.lib.s3 import EnsureBucket
from app.models import MirrorFile, MirrorRun, MirrorState
from app.services.mirror import (MirrorNotConfigured, MirrorS3ToWebdav, PickMirrorRun, QueueMirrorRun,
                                 ResumeInterruptedMirror)
from app.services.settings import studio_settings

MODULE = "app.services.mirror.mirror_s3_to_webdav"


class FakeDav:
    def __init__(self):
        self.files: dict[str, bytes] = {}
        self.folders: set[str] = set()
        self.failing = False

    def operation(self, action):
        return lambda connection: type("Operation", (), {"execute": lambda _, *arguments, **options:
                                                         action(*arguments, **options)})()

    def upload(self, source, path, content_type):
        if self.failing:
            raise RuntimeError("503 do servidor")
        self.files[path] = source.read_bytes() if isinstance(source, Path) else source

    def move(self, source, target, overwrite=False):
        assert overwrite
        self.files[target] = self.files.pop(source)

    def delete(self, path):
        for name in [name for name in self.files if name == path or name.startswith(path + "/")]:
            del self.files[name]
        self.folders.discard(path)


@pytest.fixture
def dav(monkeypatch):
    fake = FakeDav()
    monkeypatch.setattr(f"{MODULE}.webdav_connection", lambda: object())
    monkeypatch.setattr(f"{MODULE}.EnsureFolder", fake.operation(fake.folders.add))
    monkeypatch.setattr(f"{MODULE}.UploadToWebdav", fake.operation(fake.upload))
    monkeypatch.setattr(f"{MODULE}.MoveOnWebdav", fake.operation(fake.move))
    monkeypatch.setattr(f"{MODULE}.DeleteFromWebdav", fake.operation(fake.delete))
    monkeypatch.setattr(studio_settings(), "webdav_url", "https://<domínio>/dav")
    monkeypatch.setattr(studio_settings(), "webdav_mirror_dir", "Copia")
    return fake


@pytest.fixture
def bucket(monkeypatch):
    client = storage_client()
    name = f"{settings().s3_bucket}-mirror-{uuid.uuid4().hex[:8]}"
    monkeypatch.setattr(settings(), "s3_bucket", name)
    EnsureBucket(client).execute(name)
    yield client
    for item in client.list_objects_v2(Bucket=name).get("Contents", []):
        client.delete_object(Bucket=name, Key=item["Key"])
    client.delete_bucket(Bucket=name)


def put(client, key, body=b""):
    client.put_object(Bucket=settings().s3_bucket, Key=key, Body=body)


def run_mirror(session, tmp_path) -> MirrorRun:
    run = MirrorRun(state=MirrorState.RUNNING, manual=True, uploaded=0, deleted=0, failed=0)
    session.add(run)
    session.commit()
    MirrorS3ToWebdav(session, tmp_path).execute(run.id)
    session.refresh(run)
    return run


def test_mirror_copies_changes_and_removes_what_left_the_studio(session, bucket, dav, tmp_path):
    put(bucket, "Acervo/memes/", b"")
    put(bucket, "Acervo/memes/sim.mp4", b"video")
    put(bucket, "generations/1/corte.mp4", b"corte")
    first = run_mirror(session, tmp_path)
    assert first.state == MirrorState.DONE and first.uploaded == 3
    assert dav.files == {"Copia/Acervo/memes/sim.mp4": b"video", "Copia/generations/1/corte.mp4": b"corte"}
    assert "Copia/Acervo/memes" in dav.folders and not list(tmp_path.rglob("current"))

    assert run_mirror(session, tmp_path).uploaded == 0

    put(bucket, "generations/1/corte.mp4", b"corte novo")
    bucket.delete_object(Bucket=settings().s3_bucket, Key="Acervo/memes/")
    bucket.delete_object(Bucket=settings().s3_bucket, Key="Acervo/memes/sim.mp4")
    put(bucket, "Acervo/outra/", b"")
    put(bucket, "Acervo/outra/a.png", b"png")
    bucket.delete_object(Bucket=settings().s3_bucket, Key="Acervo/outra/")
    third = run_mirror(session, tmp_path)
    assert (third.state, third.uploaded, third.deleted) == (MirrorState.DONE, 2, 2)
    assert dav.files == {"Copia/generations/1/corte.mp4": b"corte novo", "Copia/Acervo/outra/a.png": b"png"}
    keys = set(session.scalars(select(MirrorFile.key)))
    assert keys == {"generations/1/corte.mp4", "Acervo/outra/a.png"}


def test_mirror_stops_after_failures_in_a_row_and_deletes_nothing(session, bucket, dav, tmp_path):
    put(bucket, "a.mp4", b"a")
    run_mirror(session, tmp_path)
    bucket.delete_object(Bucket=settings().s3_bucket, Key="a.mp4")
    for name in ("b", "c", "d", "e"):
        put(bucket, f"{name}.mp4", name.encode())
    dav.failing = True
    run = run_mirror(session, tmp_path)
    assert run.state == MirrorState.FAILED and run.failed == 3 and "3 falhas seguidas" in run.last_error
    assert dav.files == {"Copia/a.mp4": b"a"}


def test_mirror_fails_without_touching_webdav_when_s3_cannot_be_listed(session, bucket, dav, tmp_path, monkeypatch):
    put(bucket, "a.mp4", b"a")
    run_mirror(session, tmp_path)
    broken = type("Broken", (), {"execute": lambda self: (_ for _ in ()).throw(RuntimeError("S3 fora do ar"))})()
    monkeypatch.setattr(f"{MODULE}.list_objects", lambda: broken)
    run = run_mirror(session, tmp_path)
    assert run.state == MirrorState.FAILED and "S3 fora do ar" in run.last_error
    assert dav.files == {"Copia/a.mp4": b"a"}


def test_runs_are_due_by_age_not_by_clock(session, monkeypatch):
    now = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)
    monkeypatch.setattr(studio_settings(), "webdav_url", "")
    assert PickMirrorRun(session).execute(now) is None
    monkeypatch.setattr(studio_settings(), "webdav_url", "https://<domínio>/dav")
    first = PickMirrorRun(session).execute(now)
    assert session.get(MirrorRun, first).state == MirrorState.RUNNING
    done = session.get(MirrorRun, first)
    done.state, done.finished_at = MirrorState.DONE, now
    session.commit()
    assert PickMirrorRun(session).execute(now + timedelta(hours=23)) is None
    assert PickMirrorRun(session).execute(now + timedelta(days=3)) is not None
    failed = session.scalars(select(MirrorRun).order_by(MirrorRun.id.desc())).first()
    failed.state = MirrorState.FAILED
    session.commit()
    assert PickMirrorRun(session).execute(now + timedelta(days=3, minutes=30)) is None
    assert PickMirrorRun(session).execute(now + timedelta(days=3, hours=2)) is not None


def test_manual_run_and_interrupted_run_are_resumed(session, monkeypatch):
    monkeypatch.setattr(studio_settings(), "webdav_url", "")
    with pytest.raises(MirrorNotConfigured):
        QueueMirrorRun(session).execute()
    monkeypatch.setattr(studio_settings(), "webdav_url", "https://<domínio>/dav")
    queued = QueueMirrorRun(session).execute()
    assert QueueMirrorRun(session).execute().id == queued.id
    now = datetime.now(UTC)
    assert PickMirrorRun(session).execute(now) == queued.id
    ResumeInterruptedMirror(session).execute()
    session.expire_all()
    assert session.get(MirrorRun, queued.id).state == MirrorState.QUEUED


def test_settings_page_shows_the_copy_and_refuses_without_address(client, monkeypatch):
    monkeypatch.setattr(studio_settings(), "webdav_url", "")
    page = client.get("/settings").text
    assert "Cópia no WebDAV" in page and "Sincronizar agora" in page and "Desligada" in page
    assert "Preencha e salve o endereço do WebDAV" in client.post("/settings/mirror").text
