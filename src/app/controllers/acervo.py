from urllib.parse import quote, urlencode

from fastapi import APIRouter, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse

from app.services.settings import studio_settings
from app.controllers.database import DatabaseSession
from app.controllers.flash import redirect_with_flash
from app.controllers.templates import templates
from app.services.acervo import (AUTOMATIC_MAX_SECONDS, AcervoUpload, CreateAcervoFolder, DeleteAcervoItem,
                                 DescribeAcervoFolder, GetMediaItem, InvalidAcervoItem, ListAcervo, OpenAcervoFile,
                                 RenameAcervoItem, RequestDescription, RequestMoments, SaveMediaDetails,
                                 UploadToAcervo, has_moments)
from app.services.acervo.acervo_path import file_kind

router = APIRouter()


def folder_url(path: str) -> str:
    return "/acervo?" + urlencode({"path": path}) if path else "/acervo"


def item_url(path: str) -> str:
    return "/acervo/item?" + urlencode({"path": path})


def parent(path: str) -> str:
    return path.strip("/").rsplit("/", 1)[0] if "/" in path.strip("/") else ""


@router.get("/acervo", response_class=HTMLResponse)
def index(request: Request, session: DatabaseSession, path: str = ""):
    try:
        folder, problem = ListAcervo(session).execute(path), None
    except InvalidAcervoItem as error:
        folder, problem = None, str(error)
    config = studio_settings()
    return templates.TemplateResponse(request, "acervo/index.html", {
        "folder": folder, "problem": problem, "storage": config.acervo_storage, "root": config.acervo_dir})


@router.post("/acervo/upload")
async def upload(request: Request, session: DatabaseSession, path: str = Form(""),
                 files: list[UploadFile] | None = None):
    uploads = [AcervoUpload(file.filename or "", file.file, file.content_type or "") for file in files or []
               if file.filename]
    if not uploads:
        return redirect_with_flash(request, folder_url(path), "Escolha pelo menos um arquivo.", "warning")
    try:
        saved = UploadToAcervo(session).execute(path, uploads)
    except InvalidAcervoItem as error:
        return redirect_with_flash(request, folder_url(path), str(error), "danger")
    return redirect_with_flash(request, folder_url(path), f"{len(saved)} arquivo(s) enviado(s): {', '.join(saved)}. "
                                                          "As fichas estão sendo preenchidas.")


@router.post("/acervo/folders")
def create_folder(request: Request, path: str = Form(""), name: str = Form("")):
    try:
        created = CreateAcervoFolder().execute(path, name)
    except InvalidAcervoItem as error:
        return redirect_with_flash(request, folder_url(path), str(error), "danger")
    return redirect_with_flash(request, folder_url(created), f"Pasta {name.strip()} criada.")


@router.post("/acervo/rename")
def rename(request: Request, session: DatabaseSession, path: str = Form(""), name: str = Form("")):
    try:
        RenameAcervoItem(session).execute(path, name)
    except InvalidAcervoItem as error:
        return redirect_with_flash(request, folder_url(parent(path)), str(error), "danger")
    return redirect_with_flash(request, folder_url(parent(path)), f"Renomeado para {name.strip()}.")


@router.post("/acervo/delete")
def delete(request: Request, session: DatabaseSession, path: str = Form("")):
    try:
        DeleteAcervoItem(session).execute(path)
    except InvalidAcervoItem as error:
        return redirect_with_flash(request, folder_url(parent(path)), str(error), "danger")
    return redirect_with_flash(request, folder_url(parent(path)), f"{path.rsplit('/', 1)[-1]} apagado.")


@router.post("/acervo/describe")
def describe_folder(request: Request, session: DatabaseSession, path: str = Form("")):
    try:
        requested = DescribeAcervoFolder(session).execute(path)
    except InvalidAcervoItem as error:
        return redirect_with_flash(request, folder_url(path), str(error), "danger")
    return redirect_with_flash(request, folder_url(path), f"{requested} ficha(s) na fila.")


@router.get("/acervo/item", response_class=HTMLResponse)
def item(request: Request, session: DatabaseSession, path: str):
    try:
        media = GetMediaItem(session).execute(path)
    except InvalidAcervoItem as error:
        raise HTTPException(404, str(error)) from error
    path = path.strip("/")
    return templates.TemplateResponse(request, "acervo/item.html", {
        "path": path, "name": path.rsplit("/", 1)[-1], "folder": parent(path), "kind": file_kind(path),
        "media": media, "can_mark": media is not None and has_moments(media),
        "automatic_max_minutes": AUTOMATIC_MAX_SECONDS // 60, "crumbs": [(part, "/".join(path.split("/")[:index + 1]))
                                   for index, part in enumerate(parent(path).split("/")) if part]})


@router.post("/acervo/item")
def save_item(request: Request, session: DatabaseSession, path: str = Form(""), title: str = Form(""),
              description: str = Form(""), tags: str = Form("")):
    try:
        SaveMediaDetails(session).execute(path, title, description, tags)
    except InvalidAcervoItem as error:
        return redirect_with_flash(request, item_url(path), str(error), "danger")
    return redirect_with_flash(request, folder_url(parent(path)), "Ficha salva.")


@router.post("/acervo/item/describe")
def describe_item(request: Request, session: DatabaseSession, path: str = Form("")):
    try:
        requested = RequestDescription(session).execute([path])
    except InvalidAcervoItem as error:
        return redirect_with_flash(request, item_url(path), str(error), "danger")
    message = "Descrevendo de novo." if requested else "Esse arquivo já está na fila."
    return redirect_with_flash(request, item_url(path), message)


@router.post("/acervo/item/moments")
def mark_moments(request: Request, session: DatabaseSession, path: str = Form("")):
    try:
        requested = RequestMoments(session).execute(path)
    except InvalidAcervoItem as error:
        return redirect_with_flash(request, item_url(path), str(error), "danger")
    message = "Marcando os momentos." if requested else "Esse arquivo já está na fila."
    return redirect_with_flash(request, item_url(path), message)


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
