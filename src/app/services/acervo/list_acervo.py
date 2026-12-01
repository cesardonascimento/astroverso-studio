from dataclasses import dataclass, field
from datetime import datetime

from app.services.acervo.acervo_path import clean_path, file_kind, join, open_storage


@dataclass
class AcervoItem:
    name: str
    path: str
    folder: bool
    kind: str = "folder"
    size: int = 0
    modified: datetime | None = None


@dataclass
class AcervoFolder:
    path: str
    crumbs: list[tuple[str, str]]
    folders: list[AcervoItem] = field(default_factory=list)
    files: list[AcervoItem] = field(default_factory=list)


class ListAcervo:
    def execute(self, path: str) -> AcervoFolder:
        path = clean_path(path)
        storage = open_storage()
        parts = path.split("/") if path else []
        folder = AcervoFolder(path=path, crumbs=[(part, "/".join(parts[:index + 1]))
                                                 for index, part in enumerate(parts)])
        for entry in sorted(storage.list_folder.execute(join(storage.root, path)), key=lambda e: e.name.lower()):
            item_path = join(path, entry.name)
            if entry.folder:
                folder.folders.append(AcervoItem(entry.name, item_path, True))
            else:
                folder.files.append(AcervoItem(entry.name, item_path, False, file_kind(entry.name), entry.size,
                                               entry.modified))
        return folder
