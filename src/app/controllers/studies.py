from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from app.config import settings
from app.controllers.database import DatabaseSession
from app.controllers.flash import redirect_with_flash
from app.controllers.templates import templates
from app.models import StudyState, StudyView
from app.services.studies import CurrentStudy, GetStudy, InvalidStudy, ListStudies, LoadStudyPrompt, RequestStudy

router = APIRouter()
VIEWS = [StudyView.NETWORKS]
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
    if view not in VIEWS:
        raise HTTPException(404, f"visão desconhecida: {view}")
    history = ListStudies(session).execute(view)
    return templates.TemplateResponse(request, "studies/view.html", {
        "view": view, "prompt": LoadStudyPrompt().execute(view), "current": CurrentStudy(session).execute(view),
        "running": next((study for study in history if study.state in ACTIVE), None), "history": history,
        "active": ACTIVE})


@router.post("/studies/{view}")
def run(request: Request, view: str, session: DatabaseSession):
    try:
        RequestStudy(session).execute(settings().instance_name, view)
    except InvalidStudy as error:
        return redirect_with_flash(request, f"/studies/{view}", str(error), "danger")
    return redirect_with_flash(request, f"/studies/{view}", "Estudo na fila. A página atualiza sozinha.")
