import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.lib.crypto import DecryptText
from app.models import Setting
from app.services.settings.catalog import catalog_fields
from app.services.settings.current_settings import StudioSettings

logger = logging.getLogger(__name__)


class LoadStudioSettings:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> StudioSettings:
        secrets = {field.key for field in catalog_fields() if field.secret}
        decrypt = DecryptText(settings().secret_key)
        values = {}
        for row in self.session.scalars(select(Setting)):
            if row.key not in StudioSettings.model_fields:
                continue
            value = decrypt.execute(row.value) if row.key in secrets and row.value else row.value
            if value is None:
                logger.warning("Não deu para abrir %s: o SECRET_KEY mudou? Digite de novo nas Configurações.", row.key)
                continue
            values[row.key] = value
        return StudioSettings(**values)
