from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.segment import SegmentObjects
from app.models import MediaItem, MediaState
from app.services.acervo.acervo_path import join, open_storage
from app.services.acervo.fetch_media_file import fetch_media_file
from app.services.acervo.provider_file import slug
from app.services.acervo.resolve_material import ResolvedMaterial

TRANSPARENT = 250


def cutout_path(source: str, query: str) -> str:
    path = PurePosixPath(source)
    return str(path.with_name(f"{path.stem}-recorte-{slug(query)}.png"))


class CutOutObject:
    def __init__(self, session: Session, segmenter: SegmentObjects):
        self.session = session
        self.segmenter = segmenter

    def execute(self, material: ResolvedMaterial, query: str, folder: Path) -> ResolvedMaterial | None:
        if not query.strip():
            return None
        if material.image.mode == "RGBA" and material.image.getchannel("A").getextrema()[0] < TRANSPARENT:
            return material
        path = cutout_path(material.path, query)
        existing = self.session.scalars(select(MediaItem).where(MediaItem.path == path)).first()
        if existing is not None:
            image = Image.open(fetch_media_file(existing, folder))
            image.load()
            return ResolvedMaterial(image.convert("RGBA"), path, material.origin)
        cut = self.segmenter.execute(material.image, query)
        if cut is None:
            return None
        local = folder / "recorte.png"
        local.parent.mkdir(parents=True, exist_ok=True)
        cut.save(local, "PNG")
        storage = open_storage()
        storage.upload_file.execute(local, join(storage.root, path), "image/png")
        self.session.add(MediaItem(path=path, kind="image", state=MediaState.DONE, title=f"Recorte: {query}",
                                   description=f"Recorte transparente de {material.path}", tags=["recorte", query],
                                   width=cut.width, height=cut.height, size=local.stat().st_size,
                                   described_at=datetime.now(UTC)))
        self.session.flush()
        return ResolvedMaterial(cut, path, material.origin)
