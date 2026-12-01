from collections.abc import Iterator
from contextlib import ExitStack

from app.lib.storage import ObjectStream
from app.lib.webdav.connection import WebdavConnection


class ReadWebdavFile:
    def __init__(self, connection: WebdavConnection):
        self.connection = connection

    def execute(self, path: str, byte_range: str | None = None) -> ObjectStream:
        stack = ExitStack()
        client = stack.enter_context(self.connection.client())
        headers = {"Range": byte_range} if byte_range else {}
        response = stack.enter_context(client.stream("GET", self.connection.address(path), headers=headers))
        if response.status_code not in (200, 206):
            stack.close()
            raise LookupError(f"o WebDAV respondeu {response.status_code} para {path}")
        content_range = response.headers.get("Content-Range") if response.status_code == 206 else None
        length = int(response.headers.get("Content-Length", 0))
        total = int(content_range.rsplit("/", 1)[1]) if content_range else length
        return ObjectStream(chunks=self._chunks(response.iter_bytes(1024 * 256), stack),
                            content_type=response.headers.get("Content-Type", "application/octet-stream"),
                            content_length=length, content_range=content_range, total_size=total)

    def _chunks(self, chunks: Iterator[bytes], stack: ExitStack) -> Iterator[bytes]:
        with stack:
            yield from chunks
