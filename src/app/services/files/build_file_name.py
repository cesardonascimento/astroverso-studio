import re
from datetime import datetime
from zoneinfo import ZoneInfo


class BuildFileName:
    def __init__(self, timezone: str):
        self.timezone = ZoneInfo(timezone)

    def execute(self, created_at: datetime, title: str | None, fallback: str) -> str:
        stamp = created_at.astimezone(self.timezone).strftime("%Y%m%d%H%M")
        cleaned = re.sub(r'[\\/:*?"<>|\n\r\t]+', " ", title or fallback)
        return f"{stamp} - {re.sub(r' +', ' ', cleaned).strip()[:120]}"
