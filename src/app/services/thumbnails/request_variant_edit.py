from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.services.thumbnails.create_thumbnail import InvalidThumbnail
from app.services.thumbnails.editable_variant import EditableVariant
from app.services.thumbnails.queue_revision import QueueRevision

EDIT_STEP = "edit"


@dataclass
class TakeEdit:
    option: int | None = None
    moment: str = ""


@dataclass
class VariantEdit:
    variant: int
    text: str
    takes: list[TakeEdit] = field(default_factory=list)


class RequestVariantEdit:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, thumbnail_id: int, edit: VariantEdit) -> None:
        thumbnail, variant = EditableVariant(self.session).execute(thumbnail_id, edit.variant, EDIT_STEP)
        text = edit.text.strip()
        if not text:
            raise InvalidThumbnail("o texto não pode ficar vazio")
        duration = float(thumbnail.source.get("duration_s") or 0)
        changes = []
        described = [] if text == variant["text"] else [f"texto \"{text}\""]
        for position, (take, change) in enumerate(zip(variant.get("takes", []), edit.takes), start=1):
            if change.moment.strip():
                changes.append({"time": self._seconds(change.moment, duration)})
                described.append(f"pessoa {position} no momento {change.moment.strip()}")
            elif change.option is not None and change.option != take.get("option"):
                if not 0 <= change.option < len(take.get("options", [])):
                    raise InvalidThumbnail("opção de quadro inexistente")
                changes.append({"option": change.option})
                described.append(f"pessoa {position} na opção {change.option + 1}")
            else:
                changes.append({})
        if not described:
            raise InvalidThumbnail("nada mudou nesta variante")
        summary = f"Variante {edit.variant}: " + ", ".join(described)
        QueueRevision(self.session).execute(thumbnail, EDIT_STEP, {"variant": edit.variant, "text": text,
                                                                   "takes": changes, "summary": summary})

    def _seconds(self, moment: str, duration: float) -> float:
        parts = moment.strip().split(":")
        try:
            values = [float(part) for part in parts]
        except ValueError as error:
            raise InvalidThumbnail(f"momento inválido: {moment.strip()} (use m:ss)") from error
        if len(values) > 3 or any(value < 0 for value in values):
            raise InvalidThumbnail(f"momento inválido: {moment.strip()} (use m:ss)")
        seconds = sum(value * 60 ** power for power, value in enumerate(reversed(values)))
        if duration and seconds > duration:
            raise InvalidThumbnail(f"o momento {moment.strip()} passa do fim do vídeo")
        return seconds
