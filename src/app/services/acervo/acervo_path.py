from pathlib import PurePosixPath

from app.dependencies import AcervoStorage, acervo_storage

KINDS = {
    "video": {".mp4", ".mov", ".webm", ".mkv", ".m4v"},
    "image": {".jpg", ".jpeg", ".png", ".webp", ".gif"},
    "audio": {".mp3", ".wav", ".m4a", ".ogg", ".aac", ".flac"},
}


class InvalidAcervoItem(ValueError):
    pass


def clean_path(path: str) -> str:
    parts = [part.strip() for part in path.replace("\\", "/").split("/") if part.strip()]
    if any(part in (".", "..") for part in parts):
        raise InvalidAcervoItem("caminho inválido")
    return "/".join(parts)


def clean_name(name: str) -> str:
    name = name.strip()
    if not name or name in (".", "..") or "/" in name or "\\" in name:
        raise InvalidAcervoItem("nome inválido: não pode ficar vazio nem ter barras")
    return name


def file_kind(name: str) -> str:
    suffix = PurePosixPath(name).suffix.lower()
    return next((kind for kind, suffixes in KINDS.items() if suffix in suffixes), "other")


def parent_of(path: str) -> str:
    return path.rsplit("/", 1)[0] if "/" in path else ""


def join(*parts: str) -> str:
    return "/".join(part for part in parts if part)


def open_storage() -> AcervoStorage:
    storage = acervo_storage()
    if storage is None:
        raise InvalidAcervoItem("O acervo está no WebDAV, mas o endereço do WebDAV está vazio nas Configurações.")
    return storage


def existing_names(storage: AcervoStorage, path: str) -> set[str]:
    return {entry.name for entry in storage.list_folder.execute(join(storage.root, path))}
