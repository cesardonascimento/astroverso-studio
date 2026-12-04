import logging
import time
from typing import Callable

from app.lib.tools import ToolStatus
from app.services.tools.tools_state import ToolsState

log = logging.getLogger(__name__)


class CheckToolsOnStartup:
    def __init__(self, state: ToolsState, check_all: Callable[[], list[ToolStatus]], attempts: int = 10,
                 wait_seconds: float = 3):
        self.state = state
        self.check_all = check_all
        self.attempts = attempts
        self.wait_seconds = wait_seconds

    def execute(self) -> None:
        statuses: list[ToolStatus] = []
        for attempt in range(self.attempts):
            statuses = self.check_all()
            if all(status.online for status in statuses):
                break
            if attempt < self.attempts - 1:
                time.sleep(self.wait_seconds)
        self.state.statuses = {status.tool.name: status for status in statuses}
        self.state.checking = False
        for status in statuses:
            log.info("ferramenta %s: %s", status.tool.name,
                     "pronta" if status.ready else f"desligada ({status.reason})")
