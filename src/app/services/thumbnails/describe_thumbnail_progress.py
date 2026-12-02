from dataclasses import dataclass

from app.algorithms.thumbnails import get_thumbnail_algorithm
from app.models import Thumbnail, ThumbnailState


@dataclass
class ProgressStep:
    label: str
    status: str


class DescribeThumbnailProgress:
    def execute(self, thumbnail: Thumbnail) -> list[ProgressStep]:
        steps = get_thumbnail_algorithm(thumbnail.algorithm).steps
        names = [step.name for step in steps]
        if thumbnail.state == ThumbnailState.READY and thumbnail.current_step is None:
            return [ProgressStep(step.label, "done") for step in steps]
        current = names.index(thumbnail.current_step) if thumbnail.current_step in names else 0
        failed = thumbnail.state == ThumbnailState.FAILED
        return [ProgressStep(step.label, "done" if index < current else
                             ("failed" if failed else "active") if index == current else "waiting")
                for index, step in enumerate(steps)]
