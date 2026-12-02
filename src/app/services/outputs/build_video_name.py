from app.models import OutputVersion
from app.services.files import BuildFileName


class BuildVideoName:
    def __init__(self, timezone: str):
        self.timezone = timezone

    def execute(self, version: OutputVersion) -> str:
        return BuildFileName(self.timezone).execute(version.created_at, version.plan.get("title"), "corte")
