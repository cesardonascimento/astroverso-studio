from sqlalchemy import delete, or_
from sqlalchemy.orm import Session

from app.models import MediaItem
from app.services.acervo.acervo_path import InvalidAcervoItem, clean_path, join, open_storage


class DeleteAcervoItem:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, path: str) -> None:
        path = clean_path(path)
        if not path:
            raise InvalidAcervoItem("a pasta principal do acervo não pode ser apagada")
        storage = open_storage()
        storage.delete.execute(join(storage.root, path))
        self.session.execute(delete(MediaItem).where(
            or_(MediaItem.path == path, MediaItem.path.startswith(path + "/", autoescape=True))))
