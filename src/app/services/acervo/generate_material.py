import zlib
from datetime import UTC, datetime
from pathlib import Path

from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.imagegen import GenerateImage
from app.models import MediaItem, MediaState
from app.services.acervo.acervo_path import join, open_storage
from app.services.acervo.fetch_media_file import fetch_media_file
from app.services.acervo.provider_file import slug
from app.services.acervo.resolve_material import ResolvedMaterial

GENERATED_FOLDER = "gerado"
AI_TAG = "gerado por IA"
SAFETY = " No people, no faces, no text, no letters, no logos."


class GenerateMaterial:
    def __init__(self, session: Session, generator: GenerateImage):
        self.session = session
        self.generator = generator

    def execute(self, query: str, prompt: str, folder: Path) -> ResolvedMaterial | None:
        if not query.strip() or not prompt.strip():
            return None
        seed = zlib.crc32(prompt.encode()) % 100_000
        path = f"{GENERATED_FOLDER}/{slug(query)}/{slug(query)}-{seed}.png"
        existing = self.session.scalars(select(MediaItem).where(MediaItem.path == path)).first()
        if existing is not None:
            image = Image.open(fetch_media_file(existing, folder))
            image.load()
            return ResolvedMaterial(image, path, AI_TAG)
        image = self.generator.execute(prompt.strip() + SAFETY, seed=seed)
        local = folder / "gerado.png"
        local.parent.mkdir(parents=True, exist_ok=True)
        image.save(local, "PNG")
        storage = open_storage()
        storage.upload_file.execute(local, join(storage.root, path), "image/png")
        self.session.add(MediaItem(path=path, kind="image", state=MediaState.DONE, title=query.strip(),
                                   description=f"Imagem gerada por IA (Z-Image-Turbo). Prompt: {prompt.strip()}",
                                   tags=[AI_TAG, query.strip()], width=image.width, height=image.height,
                                   size=local.stat().st_size, described_at=datetime.now(UTC)))
        self.session.flush()
        return ResolvedMaterial(image, path, AI_TAG)
