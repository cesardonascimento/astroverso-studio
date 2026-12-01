from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, Response

from app.config import settings
from app.controllers.database import DatabaseSession
from app.controllers.flash import redirect_with_flash
from app.controllers.templates import templates
from app.lib.countries import ListCountries
from app.models import GrowthState
from app.services.growth import (GROWTH_NUMBERS, BuildGrowthContext, ChooseGrowthPath, GetGrowthAnalysis,
                                 InvalidGrowth, LastPreferences, ListGrowthAnalyses, ListGrowthGoals, LoadGrowthGuide,
                                 ReadGrowthParameters, RequestGrowthAnalysis, RequestPathRevision)
from app.services.studies import EFFORTS, MODELS

router = APIRouter()
ACTIVE = {GrowthState.QUEUED, GrowthState.RUNNING}


def names() -> dict:
    return {"country_names": {country.code: country.name for country in ListCountries().execute()},
            "goal_names": {goal.key: goal.name for goal in ListGrowthGoals().execute()}}


@router.get("/growth", response_class=HTMLResponse)
def index(request: Request, session: DatabaseSession):
    history = ListGrowthAnalyses(session).execute()
    return templates.TemplateResponse(request, "growth/index.html", {
        "guide": LoadGrowthGuide().execute(), "history": history, "active": ACTIVE,
        "running": next((analysis for analysis in history if analysis.state in ACTIVE), None), **names()})


@router.get("/growth/{analysis_id:int}", response_class=HTMLResponse)
def show(request: Request, analysis_id: int, session: DatabaseSession):
    try:
        analysis = GetGrowthAnalysis(session).execute(analysis_id)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    return templates.TemplateResponse(request, "growth/show.html", {
        "analysis": analysis, "active": ACTIVE,
        "number_labels": {name: parameter.label for name, parameter in GROWTH_NUMBERS.items()}, **names()})


@router.get("/growth/{analysis_id:int}/state", response_class=HTMLResponse)
def state(request: Request, analysis_id: int, session: DatabaseSession):
    analysis = GetGrowthAnalysis(session).execute(analysis_id)
    if analysis.state not in ACTIVE:
        return Response(headers={"HX-Refresh": "true"})
    return templates.TemplateResponse(request, "growth/_running.html", {"running": analysis})


def analysis_form(request: Request, session, values: dict | None = None, goals: list[str] | None = None,
                  error: str | None = None, status_code: int = 200, preferences: str | None = None):
    guide = LoadGrowthGuide().execute()
    known = ListGrowthGoals().execute()
    if values is None:
        defaults = ReadGrowthParameters().execute([goal.key for goal in known], [goal.key for goal in known],
                                                  defaults=guide.parameter_defaults)
        values = {"model": defaults.model, "effort": defaults.effort, **defaults.numbers}
    context = BuildGrowthContext(session).execute()
    return templates.TemplateResponse(request, "growth/new.html", {
        "guide": guide, "goals": known, "selected": [goal.key for goal in known] if goals is None else goals,
        "values": values, "numbers": list(GROWTH_NUMBERS.values()), "models": MODELS, "efforts": EFFORTS,
        "context": context.data, "warnings": context.warnings, "error": error,
        "preferences": LastPreferences(session).execute() if preferences is None else preferences, **names()},
        status_code=status_code)


@router.get("/growth/new", response_class=HTMLResponse)
def new(request: Request, session: DatabaseSession):
    return analysis_form(request, session)


@router.post("/growth")
async def run(request: Request, session: DatabaseSession):
    form = await request.form()
    goals = [str(goal) for goal in form.getlist("goals")]
    values = {name: str(form.get(name, "")) for name in ["model", "effort", *GROWTH_NUMBERS]}
    preferences = str(form.get("preferences", ""))
    try:
        known = [goal.key for goal in ListGrowthGoals().execute()]
        defaults = LoadGrowthGuide().execute().parameter_defaults
        parameters = ReadGrowthParameters().execute(goals, known, values, defaults)
        RequestGrowthAnalysis(session).execute(settings().instance_name, parameters, preferences)
    except InvalidGrowth as error:
        return analysis_form(request, session, values, goals, str(error), 422, preferences)
    return redirect_with_flash(request, "/growth", "Análise na fila. A página atualiza sozinha.")


@router.post("/growth/{analysis_id:int}/choose")
def choose(request: Request, analysis_id: int, session: DatabaseSession, goal: str = Form("")):
    try:
        chosen = ChooseGrowthPath(session).execute(settings().instance_name, analysis_id, goal)
    except InvalidGrowth as error:
        return redirect_with_flash(request, f"/growth/{analysis_id}", str(error), "danger")
    message = (f"Caminho escolhido: {len(chosen.plans)} planos de conta na fila. Cada conta mostra o plano quando ele "
               "fica pronto.")
    if chosen.skipped:
        message += " Ficaram de fora: " + "; ".join(chosen.skipped) + "."
    return redirect_with_flash(request, "/accounts", message)


@router.post("/growth/{analysis_id:int}/paths/{goal}/revise")
def revise_path(request: Request, analysis_id: int, goal: str, session: DatabaseSession,
                instructions: str = Form(""), web_searches: str = Form("0")):
    try:
        RequestPathRevision(session).execute(analysis_id, goal, instructions, web_searches)
    except InvalidGrowth as error:
        return redirect_with_flash(request, f"/growth/{analysis_id}", str(error), "danger")
    return redirect_with_flash(request, f"/growth/{analysis_id}", "Alteração na fila. O card atualiza sozinho.")


@router.get("/growth/{analysis_id:int}/paths/{goal}/state", response_class=HTMLResponse)
def path_state(request: Request, analysis_id: int, goal: str, session: DatabaseSession):
    analysis = GetGrowthAnalysis(session).execute(analysis_id)
    path = next((item for item in analysis.paths if item["goal"] == goal), None)
    if path is None or not path.get("revising"):
        return Response(headers={"HX-Refresh": "true"})
    return templates.TemplateResponse(request, "growth/_path_revising.html", {"analysis": analysis, "path": path})
