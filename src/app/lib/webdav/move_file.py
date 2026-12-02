from app.lib.webdav.connection import WebdavConnection


class MoveOnWebdav:
    def __init__(self, connection: WebdavConnection):
        self.connection = connection

    def execute(self, source: str, target: str, overwrite: bool = False) -> None:
        with self.connection.client() as client:
            response = client.request("MOVE", self.connection.address(source),
                                      headers={"Destination": self.connection.address(target), "Overwrite": "T" if overwrite else "F"})
        response.raise_for_status()
