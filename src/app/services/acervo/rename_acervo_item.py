from app.services.acervo.acervo_path import (InvalidAcervoItem, clean_name, clean_path, existing_names, join,
                                             open_storage, parent_of)


class RenameAcervoItem:
    def execute(self, path: str, name: str) -> str:
        path, name = clean_path(path), clean_name(name)
        if not path:
            raise InvalidAcervoItem("a pasta principal do acervo não pode ser renomeada")
        storage = open_storage()
        parent = parent_of(path)
        if path.rsplit("/", 1)[-1] == name:
            return path
        if name in existing_names(storage, parent):
            raise InvalidAcervoItem(f"já existe {name} nesta pasta")
        storage.move.execute(join(storage.root, path), join(storage.root, parent, name))
        return join(parent, name)
