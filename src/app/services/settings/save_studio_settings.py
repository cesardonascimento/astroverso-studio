from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config import settings
from app.lib.crypto import EncryptText
from app.models import Setting
from app.services.settings.catalog import catalog_fields
from app.services.settings.load_studio_settings import LoadStudioSettings
from app.services.settings.current_settings import StudioSettings, forget_studio_settings


class InvalidSettings(ValueError):
    pass


class SaveStudioSettings:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, form: dict[str, str]) -> StudioSettings:
        current = LoadStudioSettings(self.session).execute().model_dump()
        fields = catalog_fields()
        values = dict(current)
        for field in fields:
            typed = form.get(field.key, "").strip()
            if field.key not in form or (field.secret and not typed):
                continue
            if field.choices and typed not in {choice.value for choice in field.choices}:
                raise InvalidSettings(f"Valor inválido em: {field.label}.")
            values[field.key] = typed
        try:
            saved = StudioSettings(**values)
        except ValidationError as error:
            labels = {field.key: field.label for field in fields}
            wrong = ", ".join(labels.get(str(problem["loc"][0]), str(problem["loc"][0])) for problem in error.errors())
            raise InvalidSettings(f"Valor inválido em: {wrong}.") from error
        encrypt = EncryptText(settings().secret_key)
        for field in fields:
            value = str(getattr(saved, field.key))
            if field.secret and value:
                value = encrypt.execute(value)
            self.session.merge(Setting(key=field.key, value=value))
        self.session.flush()
        forget_studio_settings()
        return saved
