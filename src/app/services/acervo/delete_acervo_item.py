from app.services.acervo.acervo_path import InvalidAcervoItem, clean_path, join, open_storage


class DeleteAcervoItem:
    def execute(self, path: str) -> None:
        path = clean_path(path)
        if not path:
            raise InvalidAcervoItem("a pasta principal do acervo não pode ser apagada")
        storage = open_storage()
        storage.delete.execute(join(storage.root, path))
