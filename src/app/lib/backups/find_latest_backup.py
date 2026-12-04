from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path


@dataclass
class Backup:
    name: str
    size: int
    modified_at: datetime


class FindLatestBackup:
    def execute(self, folder: Path) -> Backup | None:
        if not folder.is_dir():
            return None
        dumps = [path for path in folder.iterdir() if path.is_file() and path.suffix == ".dump"]
        if not dumps:
            return None
        latest = max(dumps, key=lambda path: path.stat().st_mtime)
        stat = latest.stat()
        return Backup(latest.name, stat.st_size, datetime.fromtimestamp(stat.st_mtime, UTC))
