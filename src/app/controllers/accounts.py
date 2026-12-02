from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.controllers.database import DatabaseSession
from app.controllers.flash import redirect_with_flash
from app.controllers.templates import templates
from app.lib.countries import ListCountries
from app.models import Account
from app.services.accounts import (AccountForm, ArchiveAccount, GetAccount, InvalidAccount, ListAccounts,
                                   RecordMetrics, SaveAccount)
from app.services.catalog import ListNetworks
from app.services.growth import AdvanceAccountPlan, DescribePlanProgress, GetAccountPlans
from app.services.strategies import RenderMarkdown
from app.services.thumbnails import DescribeChannelStyle

router = APIRouter()


def load(session: Session, account_id: int) -> Account:
    try:
        return GetAccount(session).execute(account_id)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


def editor(request: Request, form: AccountForm, account_id: int | None = None, error: str | None = None,
           status_code: int = 200):
    networks = ListNetworks().execute()
    return templates.TemplateResponse(request, "accounts/edit.html", {
        "form": form, "account_id": account_id, "error": error, "networks": networks,
        "setups": {network.id: RenderMarkdown().execute(network.setup) for network in networks if network.setup},
        "countries": ListCountries().execute()}, status_code=status_code)


def save(request: Request, session: Session, form: AccountForm, account_id: int | None = None):
    try:
        account = SaveAccount(session).execute(form, account_id)
    except InvalidAccount as error:
        return editor(request, form, account_id, str(error), 422)
    return redirect_with_flash(request, f"/accounts/{account.id}", f"Conta {account.name} salva.")


@router.get("/accounts", response_class=HTMLResponse)
def index(request: Request, session: DatabaseSession):
    return templates.TemplateResponse(request, "accounts/index.html", {
        "accounts": ListAccounts(session).execute(),
        "networks": {network.id: network.name for network in ListNetworks().execute()},
        "countries": {country.code: country.name for country in ListCountries().execute()}})


@router.get("/accounts/new", response_class=HTMLResponse)
def new(request: Request):
    return editor(request, AccountForm(markets=["BR"]))


@router.post("/accounts")
def create(request: Request, session: DatabaseSession, network: str = Form(""), name: str = Form(""),
           handle: str = Form(""), markets: list[str] = Form([]), notes: str = Form("")):
    return save(request, session, AccountForm(network, name, handle, markets, notes))


@router.get("/accounts/{account_id}", response_class=HTMLResponse)
def show(request: Request, account_id: int, session: DatabaseSession):
    plans = GetAccountPlans(session).execute(account_id)
    account = load(session, account_id)
    return templates.TemplateResponse(request, "accounts/show.html", {
        "account": account, "plans": plans, "channel": DescribeChannelStyle().execute(account),
        "progress": DescribePlanProgress(session).execute(plans.active),
        "networks": {network.id: network.name for network in ListNetworks().execute()},
        "countries": {country.code: country.name for country in ListCountries().execute()}})


@router.get("/accounts/{account_id}/edit", response_class=HTMLResponse)
def edit(request: Request, account_id: int, session: DatabaseSession):
    account = load(session, account_id)
    form = AccountForm(account.network, account.name, account.handle, list(account.markets), account.notes)
    return editor(request, form, account_id)


@router.post("/accounts/{account_id}")
def update(request: Request, account_id: int, session: DatabaseSession, network: str = Form(""),
           name: str = Form(""), handle: str = Form(""), markets: list[str] = Form([]), notes: str = Form("")):
    load(session, account_id)
    return save(request, session, AccountForm(network, name, handle, markets, notes), account_id)


@router.post("/accounts/{account_id}/archive")
def archive(request: Request, account_id: int, session: DatabaseSession):
    load(session, account_id)
    account = ArchiveAccount(session).execute(account_id)
    return redirect_with_flash(request, "/accounts", f"Conta {account.name} arquivada.")


@router.post("/accounts/{account_id}/metrics", response_class=HTMLResponse)
def metrics(request: Request, account_id: int, session: DatabaseSession, followers: str = Form(""),
            views_30d: str = Form("")):
    load(session, account_id)
    error = None
    events = []
    try:
        RecordMetrics(session).execute(account_id, followers, views_30d)
        events = AdvanceAccountPlan(session).execute(account_id)
    except InvalidAccount as invalid:
        error = str(invalid)
    return templates.TemplateResponse(request, "accounts/_metrics.html", {
        "account": GetAccount(session).execute(account_id), "error": error},
        headers={"HX-Refresh": "true"} if events else None)
