from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.controllers.database import DatabaseSession
from app.controllers.templates import templates
from app.lib.countries import ListCountries
from app.services.categories import GroupCategoryOverviews, RankCategoryCombinations
from app.services.studies import LoadStudyPrompt

router = APIRouter()


@router.get("/studies/categories", response_class=HTMLResponse)
def index(request: Request, session: DatabaseSession):
    return templates.TemplateResponse(request, "studies/categories.html", {
        "view": "categories", "prompt": LoadStudyPrompt().execute("categories"),
        "groups": GroupCategoryOverviews().execute(RankCategoryCombinations(session).execute()),
        "country_names": {country.code: country.name for country in ListCountries().execute()}})
