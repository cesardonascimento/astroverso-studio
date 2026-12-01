from app.services.acervo.acervo_path import (InvalidAcervoItem, clean_name, clean_path, existing_names, join,
                                             open_storage)


class CreateAcervoFolder:
    def execute(self, path: str, name: str) -> str:
        path, name = clean_path(path), clean_name(name)
        storage = open_storage()
        if name in existing_names(storage, path):
            raise InvalidAcervoItem(f"já existe {name} nesta pasta")
        storage.make_folder.execute(join(storage.root, path, name))
        return join(path, name)
