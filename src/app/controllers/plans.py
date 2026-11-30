from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, Response

from app.config import settings
from app.controllers.database import DatabaseSession
from app.controllers.flash import redirect_with_flash
from app.controllers.templates import templates
from app.services.accounts import GetAccount
from app.services.catalog import ListStrategies
from app.services.growth import (EditAccountPlan, GetAccountPlans, InvalidGrowth, PlanEdits, RequestPlanRevision,
                                 ToggleManualMilestone)

router = APIRouter()


def plan_editor(request: Request, session, account_id: int, error: str | None = None, status_code: int = 200):
    try:
        account = GetAccount(session).execute(account_id)
    except LookupError as error_:
        raise HTTPException(404, str(error_)) from error_
    plan = GetAccountPlans(session).execute(account_id).active
    if plan is None:
        raise HTTPException(404, "a conta não tem plano ativo")
    return templates.TemplateResponse(request, "accounts/plan_edit.html", {
        "account": account, "plan": plan, "strategies": ListStrategies().execute(account.network), "error": error},
        status_code=status_code)


@router.get("/accounts/{account_id}/plan/state", response_class=HTMLResponse)
def plan_state(request: Request, account_id: int, session: DatabaseSession):
    plans = GetAccountPlans(session).execute(account_id)
    if plans.drafting is None:
        return Response(headers={"HX-Refresh": "true"})
    return templates.TemplateResponse(request, "accounts/_plan_drafting.html", {"plan": plans.drafting})


@router.get("/accounts/{account_id}/plan/edit", response_class=HTMLResponse)
def edit(request: Request, account_id: int, session: DatabaseSession):
    return plan_editor(request, session, account_id)


@router.post("/accounts/{account_id}/plan")
async def save(request: Request, account_id: int, session: DatabaseSession):
    form = await request.form()
    edits = PlanEdits(audience=str(form.get("audience", "")), editorial_line=str(form.get("editorial_line", "")),
                      videos_per_week=str(form.get("videos_per_week", "")),
                      strategies=[str(name) for name in form.getlist("strategies")])
    for key, value in form.items():
        parts = key.split("-")
        if not all(part.isdigit() for part in parts[1:]):
            continue
        if parts[0] == "weeks":
            edits.phase_weeks[int(parts[1])] = str(value)
        elif parts[0] == "videos":
            edits.phase_videos[int(parts[1])] = str(value)
        elif parts[0] == "target":
            edits.targets[(int(parts[1]), int(parts[2]))] = str(value)
    try:
        plan = EditAccountPlan(session).execute(account_id, edits)
    except InvalidGrowth as error:
        return plan_editor(request, session, account_id, str(error), 422)
    return redirect_with_flash(request, f"/accounts/{account_id}", f"Plano salvo como v{plan.version}.")


@router.post("/accounts/{account_id}/plan/milestones/{phase_index}/{position}")
def toggle_milestone(request: Request, account_id: int, phase_index: int, position: int, session: DatabaseSession):
    try:
        ToggleManualMilestone(session).execute(account_id, phase_index, position)
    except InvalidGrowth as error:
        return redirect_with_flash(request, f"/accounts/{account_id}", str(error), "danger")
    return redirect_with_flash(request, f"/accounts/{account_id}", "Marco atualizado.")


@router.post("/accounts/{account_id}/plan/revise")
def revise(request: Request, account_id: int, session: DatabaseSession, instructions: str = Form("")):
    try:
        plan = RequestPlanRevision(session).execute(settings().instance_name, account_id, instructions)
    except InvalidGrowth as error:
        return redirect_with_flash(request, f"/accounts/{account_id}", str(error), "danger")
    return redirect_with_flash(request, f"/accounts/{account_id}",
                               f"Revisão na fila: a v{plan.version} aparece quando ficar pronta.")
