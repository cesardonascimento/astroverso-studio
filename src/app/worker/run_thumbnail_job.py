import logging
import time
from datetime import timedelta
from pathlib import Path

from sqlalchemy import func

from app.ai.claude import ClaudeCallFailed
from app.algorithms.base import StepFailed
from app.algorithms.thumbnails import ThumbnailContext, get_thumbnail_algorithm
from app.lib.database import open_session
from app.worker.hold_waiting_job import HoldWaitingJob
from app.models import Job, JobState, Thumbnail, ThumbnailState
from app.services.costs import RecordLlmCall
from app.services.jobs import EnqueueJob
from app.services.thumbnails.record_thumbnail_event import RecordThumbnailEvent

log = logging.getLogger(__name__)


class RunThumbnailJob:
    def __init__(self, database_url: str, workspace: Path):
        self.database_url = database_url
        self.workspace = workspace

    def execute(self, job_id: int) -> None:
        with open_session(self.database_url) as session:
            job = session.get(Job, job_id)
            thumbnail = session.get(Thumbnail, job.thumbnail_id)
            thumbnail.current_step = job.step
            thumbnail.state = ThumbnailState.PREPARING
        started = time.monotonic()
        try:
            with open_session(self.database_url) as session:
                job = session.get(Job, job_id)
                thumbnail = session.get(Thumbnail, job.thumbnail_id)
                algorithm = get_thumbnail_algorithm(thumbnail.algorithm)
                step = algorithm.step_named(job.step)()
                message = step.execute(ThumbnailContext(session, thumbnail, self.workspace, job.payload or {}))
                RecordThumbnailEvent().execute(thumbnail, step.label, f"{message} · {time.monotonic() - started:.0f} s")
                job.state = JobState.DONE
                job.locked_until = None
                job.last_error = None
                following = algorithm.step_after(job.step)
                if following is None:
                    thumbnail.current_step = None
                    thumbnail.state = ThumbnailState.READY
                else:
                    EnqueueJob(session).execute(None, following.name, thumbnail_id=thumbnail.id, urgent=job.urgent)
        except Exception as error:
            log.exception("job de thumb %s falhou", job_id)
            self._register_failure(job_id, error)

    def _register_failure(self, job_id: int, error: Exception) -> None:
        with open_session(self.database_url) as session:
            job = session.get(Job, job_id)
            if HoldWaitingJob().execute(job, error):
                return
            thumbnail = session.get(Thumbnail, job.thumbnail_id)
            if isinstance(error, ClaudeCallFailed):
                RecordLlmCall(session).execute(None, job.step, error.usage, thumbnail=thumbnail)
            text = (str(error) or repr(error))[:4000]
            label = self._label(thumbnail, job.step)
            job.last_error = text
            job.locked_until = None
            if isinstance(error, StepFailed) or getattr(error, "permanent", False) or job.attempts >= job.max_attempts:
                job.state = JobState.FAILED
                thumbnail.state = ThumbnailState.FAILED
                thumbnail.last_error = text
                RecordThumbnailEvent().execute(thumbnail, label, f"falhou: {text}", ok=False)
                return
            wait = 4 ** (job.attempts - 1)
            job.state = JobState.QUEUED
            job.run_after = func.now() + timedelta(minutes=wait)
            RecordThumbnailEvent().execute(thumbnail, label, f"tentativa {job.attempts} falhou ({text[:300]}); "
                                                             f"nova tentativa em {wait} min", ok=False)

    def _label(self, thumbnail: Thumbnail, step: str) -> str:
        try:
            return get_thumbnail_algorithm(thumbnail.algorithm).step_named(step).label
        except LookupError:
            return step
