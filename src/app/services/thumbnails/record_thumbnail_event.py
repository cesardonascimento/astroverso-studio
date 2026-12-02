from datetime import datetime, timezone

from app.models import Thumbnail


class RecordThumbnailEvent:
    def execute(self, thumbnail: Thumbnail, label: str, message: str, ok: bool = True) -> None:
        event = {"at": datetime.now(timezone.utc).isoformat(), "label": label, "message": message, "ok": ok}
        thumbnail.history = [*(thumbnail.history or []), event]
