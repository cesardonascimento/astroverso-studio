from app.algorithms.thumbnails.quadros.compositions.before_after import BeforeAfter
from app.algorithms.thumbnails.quadros.compositions.explainer import Explainer
from app.algorithms.thumbnails.quadros.compositions.face_and_text import FaceAndText
from app.algorithms.thumbnails.quadros.compositions.face_off import FaceOff
from app.algorithms.thumbnails.quadros.compositions.hero_object import HeroObject
from app.algorithms.thumbnails.quadros.compositions.montage import Montage
from app.algorithms.thumbnails.quadros.compositions.staged_scene import StagedScene

COMPOSITIONS = {"rosto-texto": FaceAndText, "antes-depois": BeforeAfter, "montagem": Montage,
                "objeto-heroi": HeroObject, "confronto": FaceOff, "explicador": Explainer,
                "cena-encenada": StagedScene}

__all__ = ["COMPOSITIONS", "BeforeAfter", "Explainer", "FaceAndText", "FaceOff", "HeroObject", "Montage",
           "StagedScene"]
