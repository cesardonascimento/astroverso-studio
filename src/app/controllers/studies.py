from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from app.config import settings
from app.controllers.database import DatabaseSession
from app.controllers.flash import redirect_with_flash
from app.controllers.templates import templates
from app.models import StudyState, StudyView
from app.services.studies import (EFFORTS, MODELS, VIEW_SPECS, WEB_SEARCH_LIMITS, CurrentStudy, GetStudy,
                                  InvalidStudy, ListStudies, ListStudyOptions, LoadStudyPrompt, ReadStudyParameters,
                                  RequestStudy, StudyParameters)

router = APIRouter()
VIEWS = [StudyView.NETWORKS, StudyView.COUNTRIES]
ACTIVE = {StudyState.QUEUED, StudyState.RUNNING}


@router.get("/studies")
def index():
    return RedirectResponse(f"/studies/{StudyView.NETWORKS}", status_code=303)


@router.get("/studies/{study_id:int}", response_class=HTMLResponse)
def show(request: Request, study_id: int, session: DatabaseSession):
    try:
        study = GetStudy(session).execute(study_id)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    current = CurrentStudy(session).execute(study.view, study.country)
    return templates.TemplateResponse(request, "studies/show.html", {
        "study": study, "prompt": LoadStudyPrompt().execute(study.view),
        "is_current": current is not None and current.id == study.id, "active": ACTIVE})


@router.get("/studies/{study_id:int}/state", response_class=HTMLResponse)
def state(request: Request, study_id: int, session: DatabaseSession):
    study = GetStudy(session).execute(study_id)
    if study.state not in ACTIVE:
        return Response(headers={"HX-Refresh": "true"})
    return templates.TemplateResponse(request, "studies/_running.html", {"running": study})


@router.get("/studies/{view}", response_class=HTMLResponse)
def view_page(request: Request, view: str, session: DatabaseSession):
    ensure_view(view)
    history = ListStudies(session).execute(view)
    return templates.TemplateResponse(request, "studies/view.html", {
        "view": view, "prompt": LoadStudyPrompt().execute(view), "current": CurrentStudy(session).execute(view),
        "running": next((study for study in history if study.state in ACTIVE), None), "history": history,
        "active": ACTIVE})


def ensure_view(view: str) -> None:
    if view not in VIEWS:
        raise HTTPException(404, f"visão desconhecida: {view}")


def study_form(request: Request, session, view: str, selected: list[str] | None = None,
               parameters: StudyParameters | None = None, error: str | None = None, status_code: int = 200):
    options = ListStudyOptions(session).execute(view)
    prompt = LoadStudyPrompt().execute(view)
    return templates.TemplateResponse(request, "studies/new.html", {
        "view": view, "prompt": prompt, "spec": VIEW_SPECS[view], "options": options.options,
        "selected": options.selected if selected is None else selected,
        "parameters": parameters or ReadStudyParameters().execute(default_web_searches=prompt.web_searches),
        "models": MODELS, "efforts": EFFORTS, "search_limits": WEB_SEARCH_LIMITS, "error": error},
        status_code=status_code)


@router.get("/studies/{view}/new", response_class=HTMLResponse)
def new(request: Request, view: str, session: DatabaseSession):
    ensure_view(view)
    return study_form(request, session, view)


@router.post("/studies/{view}")
def run(request: Request, view: str, session: DatabaseSession, subjects: list[str] = Form([]),
        model: str = Form(""), web_searches: str = Form(""), effort: str = Form("")):
    ensure_view(view)
    try:
        default_searches = LoadStudyPrompt().execute(view).web_searches
        parameters = ReadStudyParameters().execute(model, web_searches, effort, default_searches)
        RequestStudy(session).execute(settings().instance_name, view, subjects, parameters)
    except InvalidStudy as error:
        draft = StudyParameters(model or settings().study_model, int(web_searches) if web_searches.isdigit() else
                                settings().study_web_searches, effort or settings().study_effort)
        return study_form(request, session, view, subjects, draft, str(error), 422)
    return redirect_with_flash(request, f"/studies/{view}", "Estudo na fila. A página atualiza sozinha.")
