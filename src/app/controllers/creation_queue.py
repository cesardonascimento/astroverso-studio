from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse

from app.controllers.database import DatabaseSession
from app.controllers.flash import redirect_with_flash
from app.controllers.templates import templates
from app.models import Output, OutputState
from app.services.creation_queue import (ApproveAllOutputs, ListCreationQueue, PauseQueue, ReadQueuePaused,
                                         ReleaseHeldJobs)
from app.services.settings import studio_settings

router = APIRouter()


@router.get("/queue", response_class=HTMLResponse)
def index(request: Request, session: DatabaseSession):
    config = studio_settings()
    awaiting = session.query(Output).filter(Output.state == OutputState.AWAITING_APPROVAL).count()
    return templates.TemplateResponse(request, "creation_queue/index.html", {
        "items": ListCreationQueue(session).execute(), "paused": ReadQueuePaused(session).execute(),
        "awaiting": awaiting, "window": config.creation_window == "on",
        "window_start": config.creation_window_start, "window_end": config.creation_window_end})


@router.post("/queue/process")
def process(request: Request, session: DatabaseSession, job_id: int | None = Form(None), urgent: str = Form("")):
    released = ReleaseHeldJobs(session).execute([job_id] if job_id else None, urgent == "1")
    return redirect_with_flash(request, "/queue", f"{released} pedido(s) liberado(s) para o worker.")


@router.post("/queue/pause")
def pause(request: Request, session: DatabaseSession, paused: str = Form("1")):
    PauseQueue(session).execute(paused == "1")
    message = "Processamento pausado: o job em andamento termina e nada novo começa." if paused == "1" \
        else "Processamento retomado."
    return redirect_with_flash(request, "/queue", message)


@router.post("/queue/approve-all")
def approve_all(request: Request, session: DatabaseSession):
    approved = ApproveAllOutputs(session).execute()
    return redirect_with_flash(request, "/queue", f"{approved} roteiro(s) aprovado(s); os renders entram na fila.")
