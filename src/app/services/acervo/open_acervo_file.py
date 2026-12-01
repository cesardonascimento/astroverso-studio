import mimetypes
from dataclasses import dataclass

from app.lib.storage import ObjectStream
from app.services.acervo.acervo_path import InvalidAcervoItem, clean_path, join, open_storage


@dataclass
class AcervoFile:
    name: str
    content_type: str
    stream: ObjectStream


class OpenAcervoFile:
    def execute(self, path: str, byte_range: str | None) -> AcervoFile:
        path = clean_path(path)
        if not path:
            raise InvalidAcervoItem("escolha um arquivo")
        storage = open_storage()
        try:
            stream = storage.read_file.execute(join(storage.root, path), byte_range)
        except Exception as error:
            raise LookupError(f"arquivo não encontrado: {path}") from error
        name = path.rsplit("/", 1)[-1]
        content_type = stream.content_type
        if content_type in ("", "application/octet-stream", "binary/octet-stream"):
            content_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
        return AcervoFile(name=name, content_type=content_type, stream=stream)
