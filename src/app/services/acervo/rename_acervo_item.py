from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import MediaItem
from app.services.acervo.acervo_path import (InvalidAcervoItem, clean_name, clean_path, existing_names, join,
                                             open_storage, parent_of)


class RenameAcervoItem:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, path: str, name: str) -> str:
        path, name = clean_path(path), clean_name(name)
        if not path:
            raise InvalidAcervoItem("a pasta principal do acervo não pode ser renomeada")
        storage = open_storage()
        parent = parent_of(path)
        target = join(parent, name)
        if path.rsplit("/", 1)[-1] == name:
            return path
        if name in existing_names(storage, parent):
            raise InvalidAcervoItem(f"já existe {name} nesta pasta")
        storage.move.execute(join(storage.root, path), join(storage.root, target))
        for item in self.session.scalars(select(MediaItem).where(
                or_(MediaItem.path == path, MediaItem.path.startswith(path + "/", autoescape=True)))):
            item.path = target + item.path[len(path):]
        return target
