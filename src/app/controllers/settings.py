from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.ai.claude import CheckClaudeKey
from app.controllers.database import DatabaseSession
from app.controllers.flash import redirect_with_flash
from app.controllers.templates import templates
from app.dependencies import webdav_connection
from app.lib.countries import ListCountries
from app.lib.webdav import CheckWebdavConnection
from app.services.media_providers import ListMediaProviders
from app.services.settings import (CATALOG, MODELS, DescribeSettings, InvalidSettings, LoadStudioSettings,
                                   SaveStudioSettings, StudioSettings, studio_settings)

router = APIRouter()


def mask(secret: str) -> str:
    return "••••" + secret[-4:] if secret else ""


def page(request: Request, session: Session, values: StudioSettings, error: str | None = None,
         status_code: int = 200):
    return templates.TemplateResponse(request, "settings/index.html", {
        "providers": ListMediaProviders(session).execute(),
        "catalog": CATALOG, "values": values.model_dump(), "mask": mask, "models": MODELS, "error": error,
        "countries": ListCountries().execute(), "machine": DescribeSettings().execute()}, status_code=status_code)


@router.get("/settings", response_class=HTMLResponse)
def index(request: Request, session: DatabaseSession):
    return page(request, session, LoadStudioSettings(session).execute())


@router.post("/settings")
async def save(request: Request, session: DatabaseSession):
    form = {key: str(value) for key, value in (await request.form()).items()}
    try:
        SaveStudioSettings(session).execute(form)
    except InvalidSettings as error:
        current = LoadStudioSettings(session).execute()
        return page(request, session, current, str(error), 422)
    return redirect_with_flash(request, "/settings", "Configurações salvas.")


@router.post("/settings/webdav-test", response_class=HTMLResponse)
def webdav_test(request: Request):
    connection = webdav_connection()
    problem = CheckWebdavConnection(connection).execute() if connection else "WebDAV desligado (endereço vazio)"
    return templates.TemplateResponse(request, "settings/_test.html", {"problem": problem})


@router.post("/settings/claude-test", response_class=HTMLResponse)
def claude_test(request: Request):
    key = studio_settings().anthropic_api_key
    problem = CheckClaudeKey().execute(key) if key else "Chave da Anthropic vazia"
    return templates.TemplateResponse(request, "settings/_test.html", {"problem": problem})
