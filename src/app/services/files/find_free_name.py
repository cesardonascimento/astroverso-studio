from app.lib.webdav import FileExists, WebdavConnection


class FindFreeName:
    def __init__(self, connection: WebdavConnection):
        self.connection = connection

    def execute(self, folder: str, base: str, extension: str) -> str:
        name, counter = base, 2
        while FileExists(self.connection).execute(f"{folder}/{name}{extension}"):
            name, counter = f"{base} ({counter})", counter + 1
        return name
