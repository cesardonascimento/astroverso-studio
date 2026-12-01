from functools import lru_cache

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.config import environment_values, settings
from app.lib.database import open_session
from app.services.settings import LoadStudioSettings, StudioSettings

FAKE_CLAUDE_KEY = "chave-falsa-dos-testes"


@lru_cache
def _saved_settings() -> StudioSettings:
    try:
        with open_session(settings().database_url) as session:
            saved = LoadStudioSettings(session).execute()
    except SQLAlchemyError:
        saved = StudioSettings()
    overrides = environment_values(list(StudioSettings.model_fields))
    return StudioSettings(**{**saved.model_dump(), **overrides,
                             "anthropic_api_key": FAKE_CLAUDE_KEY, "youtube_api_key": ""})


def settings_for_tests() -> StudioSettings:
    return _saved_settings().model_copy()


needs_webdav = pytest.mark.skipif(not _saved_settings().webdav_url, reason="WebDAV sem endereço nas Configurações")
