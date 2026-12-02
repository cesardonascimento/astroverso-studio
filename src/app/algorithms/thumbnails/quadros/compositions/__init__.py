from app.algorithms.thumbnails.quadros.compositions.before_after import BeforeAfter
from app.algorithms.thumbnails.quadros.compositions.face_and_text import FaceAndText
from app.algorithms.thumbnails.quadros.compositions.montage import Montage

COMPOSITIONS = {"rosto-texto": FaceAndText, "antes-depois": BeforeAfter, "montagem": Montage}

__all__ = ["COMPOSITIONS", "BeforeAfter", "FaceAndText", "Montage"]
