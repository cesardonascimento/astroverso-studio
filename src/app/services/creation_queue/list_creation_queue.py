from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Generation, Job, JobState, Thumbnail
from app.services.creation_queue.estimate_cost import EstimateCost


@dataclass(frozen=True)
class QueuedRequest:
    job_id: int
    kind: str
    title: str
    link: str
    created_at: datetime
    estimate: Decimal | None


class ListCreationQueue:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> list[QueuedRequest]:
        averages = EstimateCost(self.session).execute()
        items = []
        for job in self.session.scalars(select(Job).where(Job.state == JobState.HELD).order_by(Job.id)):
            if job.generation_id:
                generation = self.session.get(Generation, job.generation_id)
                networks = ", ".join(output.network for output in generation.outputs)
                estimate = averages.per_output * len(generation.outputs) if averages.per_output else None
                title = generation.inputs.get("url") or generation.inputs.get("title") or f"Geração {generation.id}"
                items.append(QueuedRequest(job.id, f"Corte · {networks}", title, f"/generations/{generation.id}",
                                           job.created_at, estimate))
            elif job.thumbnail_id:
                thumbnail = self.session.get(Thumbnail, job.thumbnail_id)
                title = thumbnail.title or thumbnail.source.get("url") or f"Thumb {thumbnail.id}"
                items.append(QueuedRequest(job.id, "Thumb", title, f"/thumbnails/{thumbnail.id}", job.created_at,
                                           averages.per_thumbnail))
        return items
