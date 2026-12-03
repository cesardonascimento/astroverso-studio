from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.controllers.database import DatabaseSession
from app.controllers.templates import templates
from app.lib.countries import ListCountries
from app.models import StudyState, StudyView
from app.services.categories import GroupCategoryOverviews, ListCategories, RankCategoryCombinations
from app.services.studies import (EFFORTS, MAX_COUNTRIES, MODELS, NUMBER_PARAMETERS, VIEW_SPECS, InvalidStudy,
                                  ListStudies, ListStudyOptions, LoadStudyPrompt, ReadStudyParameters, RequestNicheStudy)
from app.services.studies.request_niche_study import MAX_NICHE_LENGTH

router = APIRouter()
ACTIVE = {StudyState.QUEUED, StudyState.RUNNING}


@router.get("/studies/categories", response_class=HTMLResponse)
def index(request: Request, session: DatabaseSession):
    niche_studies = ListStudies(session).execute(StudyView.NICHE, limit=20)
    return templates.TemplateResponse(request, "studies/categories.html", {
        "view": "categories", "prompt": LoadStudyPrompt().execute("categories"),
        "groups": GroupCategoryOverviews().execute(RankCategoryCombinations(session).execute()),
        "niche_studies": niche_studies,
        "running": next((study for study in niche_studies if study.state in ACTIVE), None),
        "country_names": {country.code: country.name for country in ListCountries().execute()}})


def niche_form(request: Request, session, niche: str = "", countries: list[str] | None = None,
               selected: list[str] | None = None, values: dict | None = None, error: str | None = None,
               status_code: int = 200, auto: bool = False):
    prompt = LoadStudyPrompt().execute(StudyView.NICHE)
    names = list(VIEW_SPECS[StudyView.NICHE].number_parameters)
    if values is None:
        defaults = ReadStudyParameters().execute(names, defaults=prompt.parameter_defaults)
        values = {"model": defaults.model, "effort": defaults.effort, **defaults.numbers}
    options = ListStudyOptions(session).execute(StudyView.NICHE)
    return templates.TemplateResponse(request, "studies/niche_new.html", {
        "niche": niche, "auto": auto, "niches": ListCategories(session).execute(), "max_length": MAX_NICHE_LENGTH,
        "countries": ListCountries().execute(), "chosen_countries": countries or [prompt.default_country or "BR"],
        "max_countries": MAX_COUNTRIES, "options": options.options,
        "selected": options.selected if selected is None else selected, "values": values,
        "numbers": [NUMBER_PARAMETERS[name] for name in names], "models": MODELS, "efforts": EFFORTS,
        "error": error}, status_code=status_code)


@router.get("/studies/niche/new", response_class=HTMLResponse)
def new_niche(request: Request, session: DatabaseSession, niche: str = ""):
    return niche_form(request, session, niche)


@router.post("/studies/niche")
async def run_niche(request: Request, session: DatabaseSession):
    form = await request.form()
    names = list(VIEW_SPECS[StudyView.NICHE].number_parameters)
    values = {name: str(form.get(name, "")) for name in ["model", "effort", *names]}
    niche = str(form.get("niche", ""))
    countries = [str(country) for country in form.getlist("countries")]
    subjects = [str(subject) for subject in form.getlist("subjects")]
    auto = form.get("country_mode") == "auto"
    try:
        defaults = LoadStudyPrompt().execute(StudyView.NICHE).parameter_defaults
        parameters = ReadStudyParameters().execute(names, values, defaults)
        study = RequestNicheStudy(session).execute(niche, countries, subjects, parameters, auto)
    except InvalidStudy as error:
        return niche_form(request, session, niche, countries, subjects, values, str(error), 422, auto)
    return RedirectResponse(f"/studies/{study.id}", status_code=303)
