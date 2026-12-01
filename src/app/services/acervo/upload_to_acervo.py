import mimetypes
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import BinaryIO

from sqlalchemy.orm import Session

from app.services.acervo.acervo_path import clean_name, clean_path, existing_names, join, open_storage
from app.services.acervo.request_description import RequestDescription


@dataclass
class AcervoUpload:
    name: str
    file: BinaryIO
    content_type: str = ""


class UploadToAcervo:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, path: str, uploads: list[AcervoUpload]) -> list[str]:
        path = clean_path(path)
        storage = open_storage()
        taken = existing_names(storage, path)
        saved = []
        for upload in uploads:
            name = self._free_name(clean_name(PurePosixPath(upload.name.replace("\\", "/")).name), taken)
            content_type = (upload.content_type if upload.content_type not in ("", "application/octet-stream")
                            else mimetypes.guess_type(name)[0] or "application/octet-stream")
            storage.upload_file.execute(upload.file, join(storage.root, path, name), content_type)
            taken.add(name)
            saved.append(name)
        RequestDescription(self.session).execute([join(path, name) for name in saved])
        return saved

    def _free_name(self, name: str, taken: set[str]) -> str:
        stem, suffix = PurePosixPath(name).stem, PurePosixPath(name).suffix
        candidate, number = name, 2
        while candidate in taken:
            candidate, number = f"{stem} ({number}){suffix}", number + 1
        return candidate
