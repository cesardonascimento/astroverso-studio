from urllib.parse import quote

from fastapi import APIRouter, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, Response, StreamingResponse
from sqlalchemy.orm import Session

from app.controllers.database import DatabaseSession
from app.controllers.flash import redirect_with_flash
from app.controllers.require_tools import require_tools
from app.controllers.templates import templates
from app.models import Account, Thumbnail, ThumbnailState
from app.services.accounts import GetAccount
from app.services.acervo.upload_to_acervo import AcervoUpload
from app.services.catalog import ListThumbnailFonts, ListThumbnailStyles
from app.services.thumbnails import (CHANNEL_IMAGES, LOGO_POSITIONS, ChannelStyleForm, ChooseVariant,
                                     CreateThumbnail, DescribeChannelStyle, DescribeThumbnailProgress,
                                     FindSourceVideos, GetThumbnail, ImageUpload, InvalidAbTest, InvalidChannelStyle,
                                     InvalidThumbnail, ListThumbnailChannels, ListThumbnails, OpenChannelImage,
                                     OpenThumbnailFrame, OpenThumbnailImage, RenderChannelPreview,
                                     RenderStylePreview,
                                     RequestStyleSuggestion, RequestVariantEdit, RequestVariantRevision,
                                     RecordAbTest, RetryThumbnail, SaveChannelStyle, TakeEdit, ThumbnailRequest,
                                     VariantEdit)

router = APIRouter()
gallery = APIRouter(dependencies=[require_tools("thumbnails")])


def load(session: Session, account_id: int) -> Account:
    try:
        account = GetAccount(session).execute(account_id)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    if not DescribeChannelStyle().execute(account).enabled:
        raise HTTPException(404, "esta rede não usa thumbs")
    return account


def editor(request: Request, account: Account, form: ChannelStyleForm, error: str | None = None,
           status_code: int = 200, suggested: bool = False):
    return templates.TemplateResponse(request, "thumbnails/channel_style.html", {
        "account": account, "form": form, "error": error, "styles": ListThumbnailStyles().execute(),
        "fonts": ListThumbnailFonts().execute(),
        "positions": LOGO_POSITIONS, "channel": DescribeChannelStyle().execute(account),
        "suggested": suggested}, status_code=status_code)


def image_upload(upload: UploadFile | None) -> ImageUpload | None:
    if upload is None or not upload.filename or not upload.size:
        return None
    return ImageUpload(upload.file, upload.content_type or "")


@router.get("/accounts/{account_id}/thumbnails", response_class=HTMLResponse)
def edit(request: Request, account_id: int, session: DatabaseSession, use_suggestion: bool = False):
    account = load(session, account_id)
    return editor(request, account, DescribeChannelStyle().execute(account, use_suggestion).form,
                  suggested=use_suggestion)


@router.post("/accounts/{account_id}/thumbnails")
def save(request: Request, account_id: int, session: DatabaseSession, style: str = Form(""), font: str = Form(""),
         text_color: str = Form(""), highlight_color: str = Form(""), accent_color: str = Form(""),
         logo_position: str = Form("inferior-direito"), notes: str = Form(""), logo: UploadFile | None = None,
         reference: UploadFile | None = None, removed: list[str] = Form([]), faces_folder: str = Form("")):
    account = load(session, account_id)
    uploads = {"logo": image_upload(logo), "reference": image_upload(reference)}
    form = ChannelStyleForm(style, font, text_color, highlight_color, accent_color, logo_position, notes,
                            {kind: image for kind, image in uploads.items() if image}, removed, faces_folder)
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


@router.post("/accounts/{account_id}/thumbnails/suggest")
def suggest(request: Request, account_id: int, session: DatabaseSession):
    load(session, account_id)
    try:
        RequestStyleSuggestion(session).execute(account_id)
    except InvalidChannelStyle as error:
        return redirect_with_flash(request, f"/accounts/{account_id}/thumbnails", str(error), "danger")
    return redirect_with_flash(request, f"/accounts/{account_id}/thumbnails", "Pesquisa do estilo na fila.")


@router.get("/accounts/{account_id}/thumbnails/suggestion", response_class=HTMLResponse)
def suggestion(request: Request, account_id: int, session: DatabaseSession):
    account = load(session, account_id)
    return templates.TemplateResponse(request, "thumbnails/_suggestion.html", {
        "account": account, "channel": DescribeChannelStyle().execute(account),
        "styles": ListThumbnailStyles().execute()})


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


def load_thumbnail(session: Session, thumbnail_id: int) -> Thumbnail:
    try:
        return GetThumbnail(session).execute(thumbnail_id)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


def thumbnail_form(request: Request, session: Session, form: ThumbnailRequest, error: str | None = None,
                   status_code: int = 200):
    return templates.TemplateResponse(request, "thumbnails/new.html", {
        "form": form, "error": error, "channels": ListThumbnailChannels(session).execute(),
        "styles": ListThumbnailStyles().execute()}, status_code=status_code)


@gallery.get("/thumbnails", response_class=HTMLResponse)
def index(request: Request, session: DatabaseSession):
    return templates.TemplateResponse(request, "thumbnails/index.html",
                                      {"thumbnails": ListThumbnails(session).execute()})


@gallery.get("/thumbnails/new", response_class=HTMLResponse)
def new(request: Request, session: DatabaseSession, account_id: int | None = None):
    return thumbnail_form(request, session, ThumbnailRequest(account_id=account_id))


@gallery.get("/thumbnails/styles/{style_id}/preview.jpg")
def style_preview(style_id: str):
    try:
        image = RenderStylePreview().execute({"style": style_id})
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    return Response(image, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


@gallery.get("/thumbnails/sources", response_class=HTMLResponse)
def sources(request: Request, session: DatabaseSession, q: str = "", selected: int | None = None):
    return templates.TemplateResponse(request, "thumbnails/_sources.html", {
        "videos": FindSourceVideos(session).execute(q), "selected": selected})


@gallery.post("/thumbnails")
def create(request: Request, session: DatabaseSession, source_kind: str = Form("acervo"),
           media_item_id: int | None = Form(None), url: str = Form(""), video: UploadFile | None = None,
           account_id: int | None = Form(None), style: str = Form(""), title: str = Form(""),
           instructions: str = Form(""), reference: UploadFile | None = None, urgent: str = Form("")):
    upload = AcervoUpload(video.filename, video.file, video.content_type or "") if video and video.filename else None
    form = ThumbnailRequest(source_kind, media_item_id, url, upload, account_id, style, title, instructions,
                            image_upload(reference))
    try:
        thumbnail = CreateThumbnail(session).execute(form, hold=urgent != "1")
    except InvalidThumbnail as error:
        return thumbnail_form(request, session, form, str(error), 422)
    message = "Thumb em produção." if urgent == "1" else "Thumb na fila de criação."
    return redirect_with_flash(request, f"/thumbnails/{thumbnail.id}", message)


@gallery.get("/thumbnails/{thumbnail_id}", response_class=HTMLResponse)
def show(request: Request, thumbnail_id: int, session: DatabaseSession):
    thumbnail = load_thumbnail(session, thumbnail_id)
    return templates.TemplateResponse(request, "thumbnails/show.html", {
        "thumbnail": thumbnail, "steps": DescribeThumbnailProgress().execute(thumbnail)})


@gallery.get("/thumbnails/{thumbnail_id}/progress", response_class=HTMLResponse)
def progress(request: Request, thumbnail_id: int, session: DatabaseSession):
    thumbnail = load_thumbnail(session, thumbnail_id)
    return templates.TemplateResponse(request, "thumbnails/_progress.html", {
        "thumbnail": thumbnail, "steps": DescribeThumbnailProgress().execute(thumbnail)},
        headers={"HX-Refresh": "true"} if thumbnail.state != ThumbnailState.PREPARING else None)


@gallery.get("/thumbnails/{thumbnail_id}/v{version}/{variant}.jpg")
def variant_image(thumbnail_id: int, version: int, variant: int, session: DatabaseSession, mini: bool = False,
                  download: bool = False):
    thumbnail = load_thumbnail(session, thumbnail_id)
    try:
        stream = OpenThumbnailImage(session).execute(thumbnail_id, version, variant, mini)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    headers = {"Content-Length": str(stream.content_length), "Cache-Control": "private, max-age=86400"}
    if download:
        name = f"{thumbnail.title or 'thumb'} - variante {variant}.jpg"
        headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(name)}"
    return StreamingResponse(stream.chunks, media_type="image/jpeg", headers=headers)


@gallery.post("/thumbnails/{thumbnail_id}/choose")
def choose(request: Request, thumbnail_id: int, session: DatabaseSession, variant: int = Form(...)):
    load_thumbnail(session, thumbnail_id)
    try:
        ChooseVariant(session).execute(thumbnail_id, variant)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    return redirect_with_flash(request, f"/thumbnails/{thumbnail_id}", f"Variante {variant} escolhida.")


@gallery.post("/thumbnails/{thumbnail_id}/ab-test")
async def ab_test(request: Request, thumbnail_id: int, session: DatabaseSession):
    load_thumbnail(session, thumbnail_id)
    form = await request.form()
    shares = {}
    for key, value in form.items():
        if key.startswith("share_") and str(value).strip():
            try:
                shares[int(key.removeprefix("share_"))] = float(str(value).replace(",", "."))
            except ValueError:
                return redirect_with_flash(request, f"/thumbnails/{thumbnail_id}", "Porcentagem inválida.", "danger")
    try:
        RecordAbTest(session).execute(thumbnail_id, shares)
    except InvalidAbTest as error:
        return redirect_with_flash(request, f"/thumbnails/{thumbnail_id}", str(error).capitalize() + ".", "danger")
    return redirect_with_flash(request, f"/thumbnails/{thumbnail_id}",
                               "Resultado do teste A/B salvo. O Claude atualiza as lições do canal em seguida.")


@gallery.post("/thumbnails/{thumbnail_id}/retry")
def retry(request: Request, thumbnail_id: int, session: DatabaseSession):
    load_thumbnail(session, thumbnail_id)
    try:
        RetryThumbnail(session).execute(thumbnail_id)
    except LookupError as error:
        raise HTTPException(409, str(error)) from error
    return redirect_with_flash(request, f"/thumbnails/{thumbnail_id}", "Thumb na fila de novo.")


def variant_editor(request: Request, thumbnail: Thumbnail, number: int, edit: VariantEdit | None = None,
                   error: str | None = None, status_code: int = 200, revision: str = ""):
    version = thumbnail.version
    if version is None or not 1 <= number <= len(version.variants):
        raise HTTPException(404, "variante não encontrada")
    variant = version.variants[number - 1]
    return templates.TemplateResponse(request, "thumbnails/edit.html", {
        "thumbnail": thumbnail, "version": version, "number": number, "variant": variant,
        "text": edit.text if edit else variant["text"],
        "moments": [take.moment for take in edit.takes] if edit else [], "error": error, "revision": revision},
        status_code=status_code)


@gallery.get("/thumbnails/{thumbnail_id}/variants/{number}/edit", response_class=HTMLResponse)
def edit_variant(request: Request, thumbnail_id: int, number: int, session: DatabaseSession):
    return variant_editor(request, load_thumbnail(session, thumbnail_id), number)


@gallery.post("/thumbnails/{thumbnail_id}/variants/{number}/edit")
async def save_variant(request: Request, thumbnail_id: int, number: int, session: DatabaseSession):
    thumbnail = load_thumbnail(session, thumbnail_id)
    form = await request.form()
    takes = int(form["takes"]) if str(form.get("takes", "")).isdigit() else 0
    edit = VariantEdit(number, str(form.get("text", "")), [
        TakeEdit(int(form[f"option_{index}"]) if str(form.get(f"option_{index}", "")).isdigit() else None,
                 str(form.get(f"moment_{index}", ""))) for index in range(takes)])
    try:
        RequestVariantEdit(session).execute(thumbnail_id, edit)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except InvalidThumbnail as error:
        return variant_editor(request, thumbnail, number, edit, str(error), 422)
    return redirect_with_flash(request, f"/thumbnails/{thumbnail_id}", f"Edição da variante {number} na fila.")


@gallery.post("/thumbnails/{thumbnail_id}/variants/{number}/revise")
def revise_variant(request: Request, thumbnail_id: int, number: int, session: DatabaseSession,
                   revision: str = Form("")):
    thumbnail = load_thumbnail(session, thumbnail_id)
    try:
        RequestVariantRevision(session).execute(thumbnail_id, number, revision)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except InvalidThumbnail as error:
        return variant_editor(request, thumbnail, number, error=str(error), status_code=422, revision=revision)
    return redirect_with_flash(request, f"/thumbnails/{thumbnail_id}", f"Pedido da variante {number} na fila.")


@gallery.get("/thumbnails/{thumbnail_id}/takes/{name}")
def take_frame(thumbnail_id: int, name: str):
    try:
        stream = OpenThumbnailFrame().execute(thumbnail_id, name)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    return StreamingResponse(stream.chunks, media_type="image/jpeg",
                             headers={"Content-Length": str(stream.content_length),
                                      "Cache-Control": "private, max-age=86400"})

