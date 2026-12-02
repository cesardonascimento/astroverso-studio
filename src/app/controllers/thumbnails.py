from fastapi import APIRouter, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, Response, StreamingResponse
from sqlalchemy.orm import Session

from app.controllers.database import DatabaseSession
from app.controllers.flash import redirect_with_flash
from app.controllers.templates import templates
from app.models import Account
from app.services.accounts import GetAccount
from app.services.catalog import ListThumbnailFonts, ListThumbnailStyles
from app.services.thumbnails import (CHANNEL_IMAGES, LOGO_POSITIONS, ChannelStyleForm, DescribeChannelStyle,
                                     ImageUpload, InvalidChannelStyle, OpenChannelImage, RenderChannelPreview,
                                     SaveChannelStyle)

router = APIRouter()


def load(session: Session, account_id: int) -> Account:
    try:
        account = GetAccount(session).execute(account_id)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    if not DescribeChannelStyle().execute(account).enabled:
        raise HTTPException(404, "esta rede não usa thumbs")
    return account


def editor(request: Request, account: Account, form: ChannelStyleForm, error: str | None = None,
           status_code: int = 200):
    return templates.TemplateResponse(request, "thumbnails/channel_style.html", {
        "account": account, "form": form, "error": error, "styles": ListThumbnailStyles().execute(),
        "fonts": ListThumbnailFonts().execute(),
        "positions": LOGO_POSITIONS, "channel": DescribeChannelStyle().execute(account)}, status_code=status_code)


def image_upload(upload: UploadFile | None) -> ImageUpload | None:
    if upload is None or not upload.filename or not upload.size:
        return None
    return ImageUpload(upload.file, upload.content_type or "")


@router.get("/accounts/{account_id}/thumbnails", response_class=HTMLResponse)
def edit(request: Request, account_id: int, session: DatabaseSession):
    account = load(session, account_id)
    return editor(request, account, DescribeChannelStyle().execute(account).form)


@router.post("/accounts/{account_id}/thumbnails")
def save(request: Request, account_id: int, session: DatabaseSession, style: str = Form(""), font: str = Form(""),
         text_color: str = Form(""), highlight_color: str = Form(""), accent_color: str = Form(""),
         logo_position: str = Form("inferior-direito"), notes: str = Form(""), logo: UploadFile | None = None,
         reference: UploadFile | None = None, removed: list[str] = Form([])):
    account = load(session, account_id)
    uploads = {"logo": image_upload(logo), "reference": image_upload(reference)}
    form = ChannelStyleForm(style, font, text_color, highlight_color, accent_color, logo_position, notes,
                            {kind: image for kind, image in uploads.items() if image}, removed)
    try:
        SaveChannelStyle(session).execute(account_id, form)
    except InvalidChannelStyle as error:
        return editor(request, account, form, str(error), 422)
    return redirect_with_flash(request, f"/accounts/{account_id}", "Identidade das thumbs salva.")


@router.get("/accounts/{account_id}/thumbnails/preview.jpg")
def preview(account_id: int, session: DatabaseSession):
    try:
        image = RenderChannelPreview().execute(load(session, account_id))
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    return Response(image, media_type="image/jpeg", headers={"Cache-Control": "no-cache"})


@router.get("/accounts/{account_id}/thumbnails/{kind}")
def image(account_id: int, kind: str, session: DatabaseSession):
    if kind not in CHANNEL_IMAGES:
        raise HTTPException(404, "imagem desconhecida")
    try:
        stream = OpenChannelImage(session).execute(account_id, kind)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    return StreamingResponse(stream.chunks, media_type=stream.content_type,
                             headers={"Content-Length": str(stream.content_length), "Cache-Control": "no-cache"})
