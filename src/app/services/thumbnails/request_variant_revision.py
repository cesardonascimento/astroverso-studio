from sqlalchemy.orm import Session

from app.services.thumbnails.create_thumbnail import InvalidThumbnail
from app.services.thumbnails.editable_variant import EditableVariant
from app.services.thumbnails.queue_revision import QueueRevision

REVISE_STEP = "revise"
MAX_REQUEST_CHARS = 2000


class RequestVariantRevision:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, thumbnail_id: int, number: int, request: str) -> None:
        thumbnail, _ = EditableVariant(self.session).execute(thumbnail_id, number, REVISE_STEP)
        request = request.strip()
        if not request:
            raise InvalidThumbnail("escreva o que o Claude deve mudar")
        if len(request) > MAX_REQUEST_CHARS:
            raise InvalidThumbnail(f"o pedido passa de {MAX_REQUEST_CHARS} caracteres")
        QueueRevision(self.session).execute(thumbnail, REVISE_STEP, {
            "variant": number, "request": request, "summary": f"Variante {number}, pedido ao Claude: {request}"})
