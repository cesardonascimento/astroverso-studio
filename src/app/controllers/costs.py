from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.config import settings
from app.controllers.database import DatabaseSession
from app.controllers.templates import templates
from app.services.costs import DescribeBudget, MonthExpenses, MonthSpend
from app.services.settings import studio_settings

router = APIRouter()
MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
          "novembro", "dezembro"]


@router.get("/costs/month", response_class=HTMLResponse)
def month(request: Request, session: DatabaseSession):
    now = datetime.now(ZoneInfo(settings().tz))
    spent = MonthSpend(session).execute(now)
    return templates.TemplateResponse(request, "costs/_month.html", {
        "budget": DescribeBudget().execute(spent, studio_settings().monthly_budget_usd), "month": MONTHS[now.month - 1]})


@router.get("/costs/summary", response_class=HTMLResponse)
def summary(request: Request, session: DatabaseSession):
    now = datetime.now(ZoneInfo(settings().tz))
    expenses = MonthExpenses(session).execute(now)
    return templates.TemplateResponse(request, "costs/_summary.html", {
        "expenses": expenses, "month": MONTHS[now.month - 1], "previous_month": MONTHS[(now.month - 2) % 12],
        "budget": DescribeBudget().execute(expenses.total, studio_settings().monthly_budget_usd)})
