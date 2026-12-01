from urllib.parse import quote, urlencode

from fastapi import APIRouter, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse

from app.config import settings
from app.controllers.flash import redirect_with_flash
from app.controllers.templates import templates
from app.services.acervo import (AcervoUpload, CreateAcervoFolder, DeleteAcervoItem, InvalidAcervoItem, ListAcervo,
                                 OpenAcervoFile, RenameAcervoItem, UploadToAcervo)

router = APIRouter()


def folder_url(path: str) -> str:
    return "/acervo?" + urlencode({"path": path}) if path else "/acervo"


def parent(path: str) -> str:
    return path.strip("/").rsplit("/", 1)[0] if "/" in path.strip("/") else ""


@router.get("/acervo", response_class=HTMLResponse)
def index(request: Request, path: str = ""):
    try:
        folder, problem = ListAcervo().execute(path), None
    except InvalidAcervoItem as error:
        folder, problem = None, str(error)
    config = settings()
    return templates.TemplateResponse(request, "acervo/index.html", {
        "folder": folder, "problem": problem, "storage": config.acervo_storage, "root": config.acervo_dir})


@router.post("/acervo/upload")
async def upload(request: Request, path: str = Form(""), files: list[UploadFile] | None = None):
    uploads = [AcervoUpload(file.filename or "", file.file, file.content_type or "") for file in files or []
               if file.filename]
    if not uploads:
        return redirect_with_flash(request, folder_url(path), "Escolha pelo menos um arquivo.", "warning")
    try:
        saved = UploadToAcervo().execute(path, uploads)
    except InvalidAcervoItem as error:
        return redirect_with_flash(request, folder_url(path), str(error), "danger")
    return redirect_with_flash(request, folder_url(path), f"{len(saved)} arquivo(s) enviado(s): {', '.join(saved)}.")


@router.post("/acervo/folders")
def create_folder(request: Request, path: str = Form(""), name: str = Form("")):
    try:
        created = CreateAcervoFolder().execute(path, name)
    except InvalidAcervoItem as error:
        return redirect_with_flash(request, folder_url(path), str(error), "danger")
    return redirect_with_flash(request, folder_url(created), f"Pasta {name.strip()} criada.")


@router.post("/acervo/rename")
def rename(request: Request, path: str = Form(""), name: str = Form("")):
    try:
        RenameAcervoItem().execute(path, name)
    except InvalidAcervoItem as error:
        return redirect_with_flash(request, folder_url(parent(path)), str(error), "danger")
    return redirect_with_flash(request, folder_url(parent(path)), f"Renomeado para {name.strip()}.")


@router.post("/acervo/delete")
def delete(request: Request, path: str = Form("")):
    try:
        DeleteAcervoItem().execute(path)
    except InvalidAcervoItem as error:
        return redirect_with_flash(request, folder_url(parent(path)), str(error), "danger")
    return redirect_with_flash(request, folder_url(parent(path)), f"{path.rsplit('/', 1)[-1]} apagado.")


@router.get("/acervo/file")
def file(request: Request, path: str, download: bool = False):
    try:
        opened = OpenAcervoFile().execute(path, request.headers.get("range"))
    except (InvalidAcervoItem, LookupError) as error:
        raise HTTPException(404, str(error)) from error
    stream = opened.stream
    headers = {"Accept-Ranges": "bytes", "Content-Length": str(stream.content_length)}
    if stream.content_range:
        headers["Content-Range"] = stream.content_range
    disposition = "attachment" if download else "inline"
    headers["Content-Disposition"] = f"{disposition}; filename*=UTF-8''{quote(opened.name)}"
    return StreamingResponse(stream.chunks, status_code=206 if stream.content_range else 200,
                             media_type=opened.content_type, headers=headers)
