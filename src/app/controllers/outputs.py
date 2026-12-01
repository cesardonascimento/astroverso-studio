from fastapi import APIRouter, Form, HTTPException, Request
from urllib.parse import quote

from fastapi.responses import HTMLResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.algorithms import get_algorithm
from app.config import settings
from app.controllers.database import DatabaseSession
from app.controllers.flash import redirect_with_flash
from app.controllers.parameter_form import parameter_form
from app.controllers.templates import templates
from app.models import Output, VersionKind
from app.services.catalog import ListSubtitlePresets
from app.services.exports import RequestExport
from app.services.generations import DescribeParameter, DescribeProgress, InvalidRequest, UpdateParameters
from app.services.outputs import (ActionNotAllowed, ApproveOutput, BuildVideoName, CancelOutput, OpenVideo, ReplanOutput,
                                 RerenderOutput, RetryOutput)

router = APIRouter()


def load(session: Session, output_id: int) -> Output:
    output = session.get(Output, output_id)
    if output is None:
        raise HTTPException(404, "saída não encontrada")
    return output


def back(request: Request, output: Output, message: str, kind: str = "success"):
    return redirect_with_flash(request, f"/generations/{output.generation_id}#output-{output.id}", message, kind)


@router.get("/outputs/{output_id}/card", response_class=HTMLResponse)
def card(request: Request, output_id: int, session: DatabaseSession):
    output = load(session, output_id)
    return templates.TemplateResponse(request, "generations/_output.html", {
        "output": output, "generation": output.generation,
        "algorithm": get_algorithm(output.generation.algorithm), "progress": DescribeProgress(),
        "presets": ListSubtitlePresets().execute(), "describe_parameter": DescribeParameter()})


@router.post("/outputs/{output_id}/approve")
async def approve(request: Request, output_id: int, session: DatabaseSession):
    output = load(session, output_id)
    form = await request.form()
    try:
        UpdateParameters(session).execute(output.generation_id, parameter_form(form))
        ApproveOutput(session).execute(output_id, {key: form.getlist(key) for key in form.keys()})
    except (ActionNotAllowed, InvalidRequest) as error:
        session.rollback()
        return back(request, output, str(error), "danger")
    return back(request, output, "Roteiro aprovado. Renderizando.")


@router.post("/outputs/{output_id}/replan")
def replan(request: Request, session: DatabaseSession, output_id: int, text: str = Form("")):
    output = load(session, output_id)
    try:
        ReplanOutput(session).execute(output_id, text)
    except ActionNotAllowed as error:
        return back(request, output, str(error), "danger")
    return back(request, output, "Pedido enviado. Escrevendo um novo roteiro.")


@router.post("/outputs/{output_id}/cancel")
def cancel(request: Request, output_id: int, session: DatabaseSession):
    output = load(session, output_id)
    CancelOutput(session).execute(output_id)
    return back(request, output, "Saída cancelada.")


@router.post("/outputs/{output_id}/retry")
def retry(request: Request, output_id: int, session: DatabaseSession):
    output = load(session, output_id)
    try:
        RetryOutput(session).execute(output_id)
    except ActionNotAllowed as error:
        return back(request, output, str(error), "danger")
    return back(request, output, "Tentando de novo.")


@router.post("/outputs/{output_id}/revise")
def revise(request: Request, session: DatabaseSession, output_id: int, text: str = Form("")):
    output = load(session, output_id)
    try:
        ReplanOutput(session).execute(output_id, text, VersionKind.REVISION)
    except ActionNotAllowed as error:
        return back(request, output, str(error), "danger")
    return back(request, output, "Alteração enviada. O vídeo novo sai sem precisar de aprovação.")


@router.post("/outputs/{output_id}/rerender")
async def rerender(request: Request, session: DatabaseSession, output_id: int, layout: str = Form("auto"),
                   subtitle_preset: str = Form("")):
    output = load(session, output_id)
    try:
        UpdateParameters(session).execute(output.generation_id, parameter_form(await request.form()))
        RerenderOutput(session).execute(output_id, layout, subtitle_preset)
    except (ActionNotAllowed, InvalidRequest) as error:
        session.rollback()
        return back(request, output, str(error), "danger")
    return back(request, output, "Renderizando de novo.")


@router.get("/outputs/{output_id}/videos/{version}")
def video(request: Request, session: DatabaseSession, output_id: int, version: int, download: bool = False):
    try:
        opened = OpenVideo(session).execute(output_id, version, request.headers.get("range"))
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    stream = opened.stream
    headers = {"Accept-Ranges": "bytes", "Content-Length": str(stream.content_length)}
    if stream.content_range:
        headers["Content-Range"] = stream.content_range
    if download:
        name = BuildVideoName(settings().tz).execute(opened.version) + ".mp4"
        headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(name)}"
    return StreamingResponse(stream.chunks, status_code=206 if stream.content_range else 200,
                             media_type="video/mp4", headers=headers)


@router.post("/outputs/{output_id}/export")
def export(request: Request, output_id: int, session: DatabaseSession):
    output = load(session, output_id)
    try:
        requested = RequestExport(session).execute(output)
    except ActionNotAllowed as error:
        return back(request, output, str(error), "danger")
    if requested is None:
        return back(request, output, "WebDAV desligado: preencha o endereço nas Configurações.", "warning")
    return back(request, output, "Envio para o WebDAV na fila.")
