from app.lib.webdav.connection import WebdavConnection


class MoveOnWebdav:
    def __init__(self, connection: WebdavConnection):
        self.connection = connection

    def execute(self, source: str, target: str) -> None:
        with self.connection.client() as client:
            response = client.request("MOVE", self.connection.address(source),
                                      headers={"Destination": self.connection.address(target), "Overwrite": "F"})
        response.raise_for_status()
