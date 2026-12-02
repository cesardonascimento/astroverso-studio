import logging
import threading
from datetime import UTC, datetime
from pathlib import Path

from app.lib.database import open_session
from app.services.mirror import MirrorS3ToWebdav, PickMirrorRun, ResumeInterruptedMirror

log = logging.getLogger(__name__)
CHECK_EVERY_SECONDS = 30


class MirrorLoop:
    def __init__(self, database_url: str, workspace: Path, stop: threading.Event):
        self.database_url = database_url
        self.workspace = workspace
        self.stop = stop

    def execute(self) -> None:
        try:
            with open_session(self.database_url) as session:
                ResumeInterruptedMirror(session).execute()
        except Exception:
            log.exception("não deu para retomar a cópia interrompida")
        while not self.stop.is_set():
            try:
                with open_session(self.database_url) as session:
                    run_id = PickMirrorRun(session).execute(datetime.now(UTC))
                if run_id is not None:
                    with open_session(self.database_url) as session:
                        MirrorS3ToWebdav(session, self.workspace).execute(run_id)
            except Exception:
                log.exception("erro na cópia do S3")
            self.stop.wait(CHECK_EVERY_SECONDS)
