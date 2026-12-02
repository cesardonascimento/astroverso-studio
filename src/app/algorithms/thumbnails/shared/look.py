from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from app.services.catalog import ThumbnailStyle


@dataclass
class ThumbnailLook:
    style: ThumbnailStyle
    font: Path
    text_color: str
    highlight_color: str
    accent_color: str
    outline_color: str
    logo_position: str
    notes: str = ""
    logo: Image.Image | None = None
    reference: Image.Image | None = None
    reference_person: Image.Image | None = None

    def setting(self, name: str, default):
        return self.style.layout.get(name, default)
