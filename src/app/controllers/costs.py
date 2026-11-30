from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.config import settings
from app.controllers.database import DatabaseSession
from app.controllers.templates import templates
from app.services.costs import MonthSpend

router = APIRouter()
MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
          "novembro", "dezembro"]


@router.get("/costs/month", response_class=HTMLResponse)
def month(request: Request, session: DatabaseSession):
    now = datetime.now(ZoneInfo(settings().tz))
    return templates.TemplateResponse(request, "costs/_month.html", {
        "claude": MonthSpend(session).execute(now), "month": MONTHS[now.month - 1]})
