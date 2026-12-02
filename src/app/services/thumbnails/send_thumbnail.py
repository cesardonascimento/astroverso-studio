from sqlalchemy.orm import Session

from app.config import settings
from app.dependencies import read_object, webdav_connection
from app.lib.webdav import EnsureFolder, UploadToWebdav
from app.services.files import BuildFileName, FindFreeName
from app.services.settings import studio_settings
from app.services.thumbnails.create_thumbnail import InvalidThumbnail
from app.services.thumbnails.get_thumbnail import GetThumbnail
from app.services.thumbnails.record_thumbnail_event import RecordThumbnailEvent

SENT_LABEL = "Envio"


class SendThumbnail:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, thumbnail_id: int) -> str:
        thumbnail = GetThumbnail(self.session).execute(thumbnail_id)
        version = thumbnail.version
        if version is None or version.chosen is None:
            raise InvalidThumbnail("escolha uma variante antes de enviar")
        connection = webdav_connection()
        if connection is None:
            raise InvalidThumbnail("WebDAV não configurado (endereço vazio nas Configurações)")
        folder = studio_settings().webdav_dir.strip("/")
        EnsureFolder(connection).execute(folder)
        base = BuildFileName(settings().tz).execute(version.created_at, thumbnail.title, "thumb")
        name = FindFreeName(connection).execute(folder, base, ".jpg")
        image = b"".join(read_object().execute(version.variants[version.chosen - 1]["image_key"]).chunks)
        path = UploadToWebdav(connection).execute(image, f"{folder}/{name}.jpg", "image/jpeg")
        RecordThumbnailEvent().execute(thumbnail, SENT_LABEL,
                                       f"variante {version.chosen} da versão {version.version} enviada para {path}")
        return path
