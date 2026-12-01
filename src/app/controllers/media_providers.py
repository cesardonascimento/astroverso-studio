from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.controllers.database import DatabaseSession
from app.controllers.flash import redirect_with_flash
from app.controllers.templates import templates
from app.ai.claude import ClaudeCallFailed
from app.lib.media_providers import KINDS, ProviderSearchFailed
from app.models import MediaProvider
from app.services.media_providers import (DeleteMediaProvider, GetMediaProvider, InvalidProvider, ProviderForm,
                                          SaveMediaProvider, SuggestMediaProvider, TryMediaProvider)

router = APIRouter()


def load(session: Session, provider_id: int) -> MediaProvider:
    try:
        return GetMediaProvider(session).execute(provider_id)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


def editor(request: Request, form: ProviderForm, provider: MediaProvider | None = None, error: str | None = None,
           status_code: int = 200):
    return templates.TemplateResponse(request, "media_providers/edit.html", {
        "form": form, "provider": provider, "error": error, "kinds": KINDS}, status_code=status_code)


def read_form(name: str, api_key: str, auth_in: str, auth_name: str, auth_format: str, kinds: str,
              active: str) -> ProviderForm:
    return ProviderForm(name, api_key, auth_in, auth_name, auth_format, kinds, active == "on")


def save(request: Request, session: Session, form: ProviderForm, provider_id: int | None = None):
    try:
        provider = SaveMediaProvider(session).execute(form, provider_id)
    except InvalidProvider as error:
        saved = session.get(MediaProvider, provider_id) if provider_id else None
        return editor(request, form, saved, str(error), 422)
    return redirect_with_flash(request, "/settings#media-providers", f"Banco {provider.name} salvo.")


@router.get("/settings/providers/new", response_class=HTMLResponse)
def new(request: Request):
    return editor(request, ProviderForm())


@router.post("/settings/providers")
def create(request: Request, session: DatabaseSession, name: str = Form(""), api_key: str = Form(""),
           auth_in: str = Form("header"), auth_name: str = Form(""), auth_format: str = Form(""),
           kinds: str = Form(""), active: str = Form("")):
    return save(request, session, read_form(name, api_key, auth_in, auth_name, auth_format, kinds, active))


@router.post("/settings/providers/try", response_class=HTMLResponse)
def try_search(request: Request, session: DatabaseSession, provider_id: int | None = Form(None),
               name: str = Form(""), api_key: str = Form(""), auth_in: str = Form("header"),
               auth_name: str = Form(""), auth_format: str = Form(""), kinds: str = Form(""),
               active: str = Form(""), try_kind: str = Form("video"), try_query: str = Form("")):
    form = read_form(name, api_key, auth_in, auth_name, auth_format, kinds, active)
    try:
        hits, problem = TryMediaProvider(session).execute(form, provider_id, try_kind, try_query), None
    except (InvalidProvider, ProviderSearchFailed) as error:
        hits, problem = [], str(error)
    return templates.TemplateResponse(request, "media_providers/_try.html", {"hits": hits, "problem": problem})


@router.post("/settings/providers/assist", response_class=HTMLResponse)
def assist(request: Request, session: DatabaseSession, provider_id: int | None = Form(None), name: str = Form(""),
           api_key: str = Form(""), auth_in: str = Form("header"), auth_name: str = Form(""),
           auth_format: str = Form(""), kinds: str = Form(""), active: str = Form(""), docs_url: str = Form("")):
    form = read_form(name, api_key, auth_in, auth_name, auth_format, kinds, active)
    context = {"form": form, "kinds": KINDS}
    try:
        suggestion = SuggestMediaProvider(session).execute(form, docs_url.strip(), provider_id)
    except (InvalidProvider, ClaudeCallFailed) as error:
        context["assist_problem"] = str(error)
    else:
        context.update(form=suggestion.form, notes=suggestion.notes, hits=suggestion.hits,
                       problem="; ".join(suggestion.problems) or None)
    return templates.TemplateResponse(request, "media_providers/_assist.html", context)


@router.get("/settings/providers/{provider_id}", response_class=HTMLResponse)
def edit(request: Request, provider_id: int, session: DatabaseSession):
    provider = load(session, provider_id)
    return editor(request, ProviderForm.of(provider), provider)


@router.post("/settings/providers/{provider_id}")
def update(request: Request, provider_id: int, session: DatabaseSession, name: str = Form(""),
           api_key: str = Form(""), auth_in: str = Form("header"), auth_name: str = Form(""),
           auth_format: str = Form(""), kinds: str = Form(""), active: str = Form("")):
    load(session, provider_id)
    return save(request, session, read_form(name, api_key, auth_in, auth_name, auth_format, kinds, active), provider_id)


@router.post("/settings/providers/{provider_id}/delete")
def delete(request: Request, provider_id: int, session: DatabaseSession):
    try:
        name = DeleteMediaProvider(session).execute(provider_id)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    return redirect_with_flash(request, "/settings#media-providers", f"Banco {name} apagado.")
