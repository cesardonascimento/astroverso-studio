from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.algorithms import ALGORITHMS
from app.controllers.database import DatabaseSession
from app.controllers.parameter_form import parameter_form
from app.controllers.require_tools import require_tools
from app.controllers.templates import templates
from app.services.catalog import ListNetworks, ListSubtitlePresets
from app.services.generations import BuildTargets, CreateGeneration, InvalidRequest

router = APIRouter(dependencies=[require_tools("generations")])


def render_form(request: Request, error: str | None = None, values: dict | None = None, status_code: int = 200):
    values = values or {}
    parameter_values = {key.removeprefix("parameter."): value for key, value in values.items()
                        if key.startswith("parameter.")}
    return templates.TemplateResponse(request, "generations/new.html", {
        "algorithms": list(ALGORITHMS.values()), "networks": ListNetworks().execute(),
        "presets": ListSubtitlePresets().execute(), "error": error, "values": values,
        "parameter_values": parameter_values}, status_code=status_code)


@router.get("/generations/new", response_class=HTMLResponse)
def new(request: Request):
    return render_form(request)


@router.post("/generations")
async def create(request: Request, session: DatabaseSession):
    form = await request.form()
    data = {key: form.getlist(key) for key in form.keys()}
    algorithm = (data.get("algorithm") or [""])[0]
    inputs = {key.removeprefix("input."): values[0] for key, values in data.items() if key.startswith("input.")}
    try:
        hold = form.get("urgent") != "1"
        generation = CreateGeneration(session).execute(algorithm, inputs, BuildTargets().execute(data),
                                                       parameter_form(form), hold)
    except (InvalidRequest, LookupError) as error:
        session.rollback()
        return render_form(request, str(error), {key: values[0] for key, values in data.items()}, 422)
    return RedirectResponse(f"/generations/{generation.id}", status_code=303)
