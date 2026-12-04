import logging
from datetime import timedelta
from pathlib import Path

from sqlalchemy import func

from app.ai.claude import ClaudeCallFailed
from app.lib.database import open_session
from app.worker.hold_waiting_job import HoldWaitingJob
from app.models import Job, JobState, MediaItem, MediaState
from app.services.acervo import IMPORT_STEP, MOMENTS_STEP, DescribeMediaItem, ImportMediaFile, MarkMoments
from app.services.costs import RecordLlmCall

log = logging.getLogger(__name__)


class RunMediaJob:
    def __init__(self, database_url: str, workspace: Path):
        self.database_url = database_url
        self.workspace = workspace

    def execute(self, job_id: int) -> None:
        with open_session(self.database_url) as session:
            job = session.get(Job, job_id)
            item = session.get(MediaItem, job.media_item_id)
            item.state = MediaState.DESCRIBING
        try:
            with open_session(self.database_url) as session:
                job = session.get(Job, job_id)
                item = session.get(MediaItem, job.media_item_id)
                if job.step == IMPORT_STEP:
                    ImportMediaFile(session, self.workspace).execute(item, job.payload["url"])
                else:
                    step = MarkMoments if job.step == MOMENTS_STEP else DescribeMediaItem
                    step(session, self.workspace).execute(item)
                job.state = JobState.DONE
                job.locked_until = None
                job.last_error = None
        except Exception as error:
            log.exception("ficha do acervo do job %s falhou", job_id)
            self._register_failure(job_id, error)

    def _register_failure(self, job_id: int, error: Exception) -> None:
        with open_session(self.database_url) as session:
            job = session.get(Job, job_id)
            if HoldWaitingJob().execute(job, error):
                return
            item = session.get(MediaItem, job.media_item_id)
            if isinstance(error, ClaudeCallFailed):
                RecordLlmCall(session).execute(None, job.step, error.usage, media_item=item)
            text = (str(error) or repr(error))[:4000]
            job.last_error = text
            job.locked_until = None
            item.last_error = text
            if getattr(error, "permanent", False) or job.attempts >= job.max_attempts:
                job.state = JobState.FAILED
                keeps_details = job.step == MOMENTS_STEP and item.described_at is not None
                item.state = MediaState.DONE if keeps_details else MediaState.FAILED
                item.last_error = f"Os momentos falharam: {text}" if keeps_details else text
                return
            job.state = JobState.QUEUED
            item.state = MediaState.PENDING
            job.run_after = func.now() + timedelta(minutes=4 ** (job.attempts - 1))
