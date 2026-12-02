import io
import uuid

from app.dependencies import webdav_connection
from app.lib.webdav import DeleteFromWebdav, EnsureFolder, ListWebdavFolder, MoveOnWebdav, UploadToWebdav
from tests.markers import needs_webdav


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
    MoveOnWebdav(connection).execute(f"{base}/pasta com espaço", f"{base}/nova")
    assert [entry.name for entry in ListWebdavFolder(connection).execute(base)] == ["nova"]
    DeleteFromWebdav(connection).execute(base)
    assert ListWebdavFolder(connection).execute(base) == []


@needs_webdav
def test_check_mirror_connection_creates_the_folder_and_writes(monkeypatch):
    from app.services.mirror import CheckMirrorConnection
    from app.services.settings import studio_settings

    base = f"Studio/teste-{uuid.uuid4().hex[:8]}"
    monkeypatch.setattr(studio_settings(), "webdav_mirror_dir", base)
    assert CheckMirrorConnection().execute() == ""
    assert ListWebdavFolder(webdav_connection()).execute(base) == []
    DeleteFromWebdav(webdav_connection()).execute(base)
