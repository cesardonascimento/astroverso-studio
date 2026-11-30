from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from app.config import settings
from app.lib.countries import ListCountries
from app.controllers.database import DatabaseSession
from app.controllers.flash import redirect_with_flash
from app.controllers.templates import templates
from app.models import StudyState, StudyView
from app.services.studies import (EFFORTS, MODELS, NUMBER_PARAMETERS, VIEW_SPECS, CurrentStudy, GetStudy,
                                  InvalidStudy, ListStudies, ListStudyCountries, ListStudyOptions, LoadStudyPrompt,
                                  ReadStudyParameters, RequestStudy)

router = APIRouter()


def country_names() -> dict[str, str]:
    return {country.code: country.name for country in ListCountries().execute()}


def network_labels(session) -> dict[str, str]:
    return {option.key: option.label for option in ListStudyOptions(session).execute(StudyView.TOPICS).options}
VIEWS = [StudyView.NETWORKS, StudyView.COUNTRIES, StudyView.TOPICS]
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
        "is_current": current is not None and current.id == study.id, "active": ACTIVE,
        "number_labels": {name: parameter.label for name, parameter in NUMBER_PARAMETERS.items()},
        "network_labels": network_labels(session), "country_names": country_names()})


@router.get("/studies/{study_id:int}/state", response_class=HTMLResponse)
def state(request: Request, study_id: int, session: DatabaseSession):
    study = GetStudy(session).execute(study_id)
    if study.state not in ACTIVE:
        return Response(headers={"HX-Refresh": "true"})
    return templates.TemplateResponse(request, "studies/_running.html", {"running": study})


@router.get("/studies/{view}", response_class=HTMLResponse)
def view_page(request: Request, view: str, session: DatabaseSession, country: str = ""):
    ensure_view(view)
    prompt = LoadStudyPrompt().execute(view)
    spec = VIEW_SPECS[view]
    studied = ListStudyCountries(session).execute(view) if spec.needs_country else []
    country = (country.upper() or (studied[0] if studied else prompt.default_country)) if spec.needs_country else None
    history = ListStudies(session).execute(view, country)
    return templates.TemplateResponse(request, "studies/view.html", {
        "view": view, "prompt": prompt, "spec": spec, "country": country, "studied_countries": studied,
        "country_names": country_names(), "network_labels": network_labels(session),
        "current": CurrentStudy(session).execute(view, country),
        "running": next((study for study in history if study.state in ACTIVE), None), "history": history,
        "active": ACTIVE})


def ensure_view(view: str) -> None:
    if view not in VIEWS:
        raise HTTPException(404, f"visão desconhecida: {view}")


def study_form(request: Request, session, view: str, selected: list[str] | None = None,
               values: dict[str, str] | None = None, error: str | None = None, status_code: int = 200,
               country: str = ""):
    options = ListStudyOptions(session).execute(view)
    prompt = LoadStudyPrompt().execute(view)
    spec = VIEW_SPECS[view]
    if values is None:
        defaults = ReadStudyParameters().execute(list(spec.number_parameters), defaults=prompt.parameter_defaults)
        values = {"model": defaults.model, "effort": defaults.effort, **defaults.numbers}
    return templates.TemplateResponse(request, "studies/new.html", {
        "view": view, "prompt": prompt, "spec": spec, "options": options.options,
        "countries": ListCountries().execute(), "country": country or prompt.default_country,
        "selected": options.selected if selected is None else selected, "values": values,
        "numbers": [NUMBER_PARAMETERS[name] for name in spec.number_parameters], "models": MODELS,
        "efforts": EFFORTS, "error": error}, status_code=status_code)


@router.get("/studies/{view}/new", response_class=HTMLResponse)
def new(request: Request, view: str, session: DatabaseSession, country: str = ""):
    ensure_view(view)
    return study_form(request, session, view, country=country.upper())


@router.post("/studies/{view}")
async def run(request: Request, view: str, session: DatabaseSession):
    ensure_view(view)
    form = await request.form()
    subjects = [str(subject) for subject in form.getlist("subjects")]
    names = list(VIEW_SPECS[view].number_parameters)
    values = {name: str(form.get(name, "")) for name in ["model", "effort", *names]}
    country = str(form.get("country", "")).upper() or None
    try:
        defaults = LoadStudyPrompt().execute(view).parameter_defaults
        parameters = ReadStudyParameters().execute(names, values, defaults)
        study = RequestStudy(session).execute(settings().instance_name, view, subjects, parameters, country)
    except InvalidStudy as error:
        return study_form(request, session, view, subjects, values, str(error), 422, country or "")
    target = f"/studies/{view}?country={study.country}" if study.country else f"/studies/{view}"
    return redirect_with_flash(request, target, "Estudo na fila. A página atualiza sozinha.")
