import pytest

from app.config import settings

needs_webdav = pytest.mark.skipif(not settings().webdav_url, reason="WEBDAV_URL vazio no .env")
