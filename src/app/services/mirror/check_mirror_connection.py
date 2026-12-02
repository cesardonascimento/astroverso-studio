from app.dependencies import webdav_connection
from app.lib.webdav import CheckWebdavConnection, DeleteFromWebdav, EnsureFolder, UploadToWebdav
from app.services.mirror.remote_path import remote_path
from app.services.settings import studio_settings

TEST_FILE = ".astroverso-studio-teste"


class CheckMirrorConnection:
    def execute(self) -> str:
        connection = webdav_connection()
        if connection is None:
            return "WebDAV desligado (endereço vazio)"
        problem = CheckWebdavConnection(connection).execute()
        if problem:
            return problem
        root = studio_settings().webdav_mirror_dir
        test = remote_path(root, TEST_FILE)
        try:
            EnsureFolder(connection).execute(root)
            UploadToWebdav(connection).execute(b"ok", test, "text/plain")
            DeleteFromWebdav(connection).execute(test)
        except Exception as error:
            return f"conectou, mas não deu para gravar em {remote_path(root) or '/'}: {error}"
        return ""
