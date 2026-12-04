import logging
import threading
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from app.config import settings
from app.lib.database import open_session
from app.services.creation_queue import OpenCreationWindow, ReadQueuePaused
from app.services.settings import studio_settings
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
                    if self.lane == "main":
                        self._open_window(session)
                    paused = ReadQueuePaused(session).execute()
                    job = None if paused else ClaimJob(session, self.lane, self.loaded_tool).execute()
                    job_id = job.id if job else None
                    self.loaded_tool = gpu_steps().get(job.step, self.loaded_tool) if job else self.loaded_tool
                if job_id is None:
                    self.stop.wait(2)
                    continue
                RunJob(self.database_url, self.workspace).execute(job_id)
            except Exception:
                log.exception("erro no worker")
                self.stop.wait(10)

    def _open_window(self, session) -> None:
        config = studio_settings()
        now = datetime.now(ZoneInfo(settings().tz))
        released = OpenCreationWindow(session).execute(now, config.creation_window == "on",
                                                       config.creation_window_start, config.creation_window_end)
        if released:
            log.info("janela da fila de criação aberta: %s pedidos liberados", released)
