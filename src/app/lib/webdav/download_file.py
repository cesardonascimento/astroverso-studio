from pathlib import Path

from app.lib.webdav.connection import WebdavConnection


class DownloadFromWebdav:
    def __init__(self, connection: WebdavConnection):
        self.connection = connection

    def execute(self, path: str, destination: Path) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with self.connection.client() as client, client.stream("GET", self.connection.address(path)) as response:
            response.raise_for_status()
            with destination.open("wb") as file:
                for chunk in response.iter_bytes(1024 * 1024):
                    file.write(chunk)
        return destination
