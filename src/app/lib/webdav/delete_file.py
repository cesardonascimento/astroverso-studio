from app.lib.webdav.connection import WebdavConnection


class DeleteFromWebdav:
    def __init__(self, connection: WebdavConnection):
        self.connection = connection

    def execute(self, path: str) -> None:
        with self.connection.client() as client:
            response = client.delete(self.connection.address(path))
        if response.status_code != 404:
            response.raise_for_status()
