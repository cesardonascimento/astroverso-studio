import logging
import threading
from pathlib import Path

from app.lib.database import open_session
from app.worker.claim_job import ClaimJob
from app.worker.gpu_steps import gpu_steps
from app.worker.run_job import RunJob

log = logging.getLogger(__name__)


class WorkerLoop:
    def __init__(self, database_url: str, workspace: Path, stop: threading.Event, lane: str = "main"):
        self.database_url = database_url
        self.workspace = workspace
        self.stop = stop
        self.lane = lane
        self.loaded_tool: str | None = None

    def execute(self) -> None:
        while not self.stop.is_set():
            try:
                with open_session(self.database_url) as session:
                    job = ClaimJob(session, self.lane, self.loaded_tool).execute()
                    job_id = job.id if job else None
                    self.loaded_tool = gpu_steps().get(job.step, self.loaded_tool) if job else self.loaded_tool
                if job_id is None:
                    self.stop.wait(2)
                    continue
                RunJob(self.database_url, self.workspace).execute(job_id)
            except Exception:
                log.exception("erro no worker")
                self.stop.wait(10)
