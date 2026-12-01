from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import environment_values
from app.models import Setting
from app.services.settings.save_studio_settings import SaveStudioSettings
from app.services.settings.current_settings import StudioSettings

PLACEHOLDER = "toBeModified"


class ImportEnvironmentSettings:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> list[str]:
        saved = set(self.session.scalars(select(Setting.key)))
        found = environment_values([key for key in StudioSettings.model_fields if key not in saved])
        missing = {key: value for key, value in found.items() if value != PLACEHOLDER}
        if missing:
            SaveStudioSettings(self.session).execute(missing)
        return sorted(missing)
