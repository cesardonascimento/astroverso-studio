import io
import uuid

from app.dependencies import webdav_connection
from app.lib.webdav import (DeleteFromWebdav, EnsureFolder, ListWebdavFolder, MoveOnWebdav, ReadWebdavFile,
                            UploadToWebdav)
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
    stream = ReadWebdavFile(connection).execute(f"{base}/pasta com espaço/a b.txt", "bytes=2-4")
    assert b"".join(stream.chunks) == b"234" and stream.total_size == 10
    MoveOnWebdav(connection).execute(f"{base}/pasta com espaço", f"{base}/nova")
    assert [entry.name for entry in ListWebdavFolder(connection).execute(base)] == ["nova"]
    DeleteFromWebdav(connection).execute(base)
    assert ListWebdavFolder(connection).execute(base) == []
