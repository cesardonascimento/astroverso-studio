import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.config import APP_DIR, settings
from app.lib.database.migrate import MigrateDatabase
from app.models import Base
from app.services.settings import current_settings, forget_studio_settings
from tests.markers import settings_for_tests


@pytest.fixture(autouse=True)
def tools_offline(monkeypatch):
    monkeypatch.setattr("app.controllers.settings.tool_statuses", lambda: [])


@pytest.fixture(autouse=True)
def tools_ready(monkeypatch):
    from app.dependencies import tools
    from app.lib.tools import ToolStatus
    from app.services.tools import TOOLS_STATE

    from app.services.tools import FEATURES

    required = {name for feature in FEATURES.values() for name in feature.tools}
    statuses = {tool.name: ToolStatus(tool, online=True, ready=True) for tool in tools() if tool.name in required}
    monkeypatch.setattr(TOOLS_STATE, "checking", False)
    monkeypatch.setattr(TOOLS_STATE, "statuses", statuses)
    return TOOLS_STATE


@pytest.fixture(autouse=True)
def studio_config(monkeypatch):
    current = settings_for_tests()
    monkeypatch.setattr(current_settings, "_read", lambda: current)
    forget_studio_settings()
    yield current
    forget_studio_settings()


@pytest.fixture(scope="session")
def database_url() -> str:
    config = settings()
    test_name = f"{config.database_name}_test"
    admin = create_engine(config.database_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{test_name}" WITH (FORCE)'))
        connection.execute(text(f'CREATE DATABASE "{test_name}"'))
    admin.dispose()
    url = config.database_url.rsplit("/", 1)[0] + f"/{test_name}"
    MigrateDatabase(APP_DIR.parent / "alembic.ini").execute(url)
    return url


@pytest.fixture
def session(database_url: str):
    engine = create_engine(database_url)
    with engine.begin() as connection:
        tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    with Session(engine, expire_on_commit=False) as db_session:
        yield db_session
    engine.dispose()


@pytest.fixture
def client(session, monkeypatch):
    from fastapi.testclient import TestClient

    from app.controllers.database import database
    from app.main import app

    def test_database():
        yield session
        session.commit()

    app.dependency_overrides[database] = test_database
    test_client = TestClient(app)
    test_client.post("/login", data={"password": settings().studio_password})
    yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def test_bucket(monkeypatch):
    from app.dependencies import storage_client
    from app.lib.s3 import EnsureBucket

    monkeypatch.setattr(settings(), "s3_bucket", f"{settings().s3_bucket}-test")
    EnsureBucket(storage_client()).execute(settings().s3_bucket)
    return settings().s3_bucket
