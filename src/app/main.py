import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.config import APP_DIR, WORK_DIR, settings
from app.controllers import (acervo, accounts, auth, categories, costs, creation_queue, dashboard, generations, growth,
                             media_providers, new_generation, outputs, plans, settings as settings_page, strategies,
                             studies, thumbnails, voice)
from app.controllers.require_login import RequireLogin
from app.controllers.require_tools import ToolsRequired
from app.controllers.templates import templates
from app.dependencies import storage_client, tool_statuses, use_video_tool
from app.lib.database import open_session
from app.lib.database.migrate import MigrateDatabase
from app.lib.s3 import EnsureBucket
from app.services.settings import ImportEnvironmentSettings
from app.services.tools import TOOLS_STATE, CheckToolsOnStartup
from app.worker import MirrorLoop, ReleaseInterruptedJobs, WorkerLoop

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    config = settings()
    MigrateDatabase(APP_DIR.parent / "alembic.ini").execute(config.database_url)
    with open_session(config.database_url) as session:
        imported = ImportEnvironmentSettings(session).execute()
        released = ReleaseInterruptedJobs(session).execute()
    if released:
        logging.info("Jobs interrompidos pelo reinício voltaram para a fila: %s", released)
    if imported:
        logging.info("Configurações copiadas do .env para o banco: %s", ", ".join(imported))
    EnsureBucket(storage_client()).execute(config.s3_bucket)
    use_video_tool()
    tools_check = CheckToolsOnStartup(TOOLS_STATE, tool_statuses)
    threading.Thread(target=tools_check.execute, daemon=True, name="tools").start()
    stop = threading.Event()
    for lane in ("main", "research"):
        worker = WorkerLoop(config.database_url, WORK_DIR, stop, lane)
        threading.Thread(target=worker.execute, daemon=True, name=f"worker-{lane}").start()
    mirror = MirrorLoop(config.database_url, WORK_DIR, stop)
    threading.Thread(target=mirror.execute, daemon=True, name="mirror").start()
    yield
    stop.set()


app = FastAPI(title="Astroverso Studio", lifespan=lifespan)
app.add_middleware(RequireLogin)
app.add_middleware(SessionMiddleware, secret_key=settings().secret_key, session_cookie="studio_session",
                   max_age=60 * 60 * 24 * 30, same_site="lax")
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(new_generation.router)
app.include_router(generations.router)
app.include_router(outputs.router)
app.include_router(strategies.router)
app.include_router(acervo.router)
app.include_router(accounts.router)
app.include_router(thumbnails.router)
app.include_router(creation_queue.router)
app.include_router(thumbnails.gallery)
app.include_router(plans.router)
app.include_router(costs.router)
app.include_router(categories.router)
app.include_router(studies.router)
app.include_router(growth.router)
app.include_router(media_providers.router)
app.include_router(settings_page.router)
app.include_router(voice.router)


@app.exception_handler(ToolsRequired)
def tools_required(request: Request, error: ToolsRequired):
    name = "tools/_required.html" if request.headers.get("HX-Request") else "tools/required.html"
    return templates.TemplateResponse(request, name, {"feature": error.feature, "missing": error.missing,
                                                      "checking": error.checking}, status_code=503)


@app.get("/health")
def health() -> dict:
    return {"ok": True}
