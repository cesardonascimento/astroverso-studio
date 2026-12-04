from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.ai.claude import CheckClaudeKey
from app.controllers.database import DatabaseSession
from app.controllers.flash import redirect_with_flash
from app.controllers.templates import templates
from app.dependencies import tool_statuses
from app.lib.countries import ListCountries
from app.services.media_providers import ListMediaProviders
from app.services.tools import TOOLS_STATE
from app.services.mirror import CheckMirrorConnection, DescribeMirror, MirrorNotConfigured, QueueMirrorRun
from app.services.settings import (CATALOG, DescribeSettings, DescribeTool, InvalidSettings, LoadStudioSettings,
                                   SaveStudioSettings, StudioSettings, studio_settings)

router = APIRouter()


def mask(secret: str) -> str:
    return "••••" + secret[-4:] if secret else ""


def page(request: Request, session: Session, values: StudioSettings, error: str | None = None,
         status_code: int = 200):
    statuses = tool_statuses()
    return templates.TemplateResponse(request, "settings/index.html", {
        "providers": ListMediaProviders(session).execute(),
        "catalog": CATALOG, "values": values.model_dump(), "mask": mask, "error": error,
        "recommended": {key: field.default for key, field in StudioSettings.model_fields.items()},
        "countries": ListCountries().execute(), "tools": {status.tool.name: DescribeTool().execute(status)
                                                         for status in statuses},
        "machine": DescribeSettings().execute(statuses, TOOLS_STATE),
        "mirror": DescribeMirror(session).execute()}, status_code=status_code)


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
    problem = CheckMirrorConnection().execute()
    return templates.TemplateResponse(request, "settings/_test.html", {"problem": problem})


@router.get("/settings/mirror", response_class=HTMLResponse)
def mirror_status(request: Request, session: DatabaseSession):
    return templates.TemplateResponse(request, "settings/_mirror.html", {"mirror": DescribeMirror(session).execute()})


@router.post("/settings/mirror", response_class=HTMLResponse)
def mirror_now(request: Request, session: DatabaseSession):
    problem = None
    try:
        QueueMirrorRun(session).execute()
        session.flush()
    except MirrorNotConfigured as error:
        problem = str(error)
    return templates.TemplateResponse(request, "settings/_mirror.html",
                                      {"mirror": DescribeMirror(session).execute(), "problem": problem})


@router.post("/settings/claude-test", response_class=HTMLResponse)
def claude_test(request: Request):
    key = studio_settings().anthropic_api_key
    problem = CheckClaudeKey().execute(key) if key else "Chave da Anthropic vazia"
    return templates.TemplateResponse(request, "settings/_test.html", {"problem": problem})
