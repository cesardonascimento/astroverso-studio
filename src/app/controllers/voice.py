from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse

from app.controllers.database import DatabaseSession
from app.controllers.flash import redirect_with_flash
from app.controllers.templates import templates
from app.services.settings import studio_settings
from app.services.tools import tool_ready
from app.services.voice import ENGINES, InvalidVoiceTest, ListVoiceTests, OpenVoiceAudio, RequestVoiceTest, VoiceTestForm

router = APIRouter()


def page(request: Request, session: DatabaseSession, form: VoiceTestForm, error: str = "", status: int = 200):
    config = studio_settings()
    available = {"local": tool_ready("tts"),
                 "elevenlabs": bool(config.elevenlabs_api_key and config.elevenlabs_voice_id)}
    return templates.TemplateResponse(request, "voice/index.html", {
        "form": form, "error": error, "engines": ENGINES, "available": available,
        "tests": ListVoiceTests(session).execute()}, status_code=status)


@router.get("/voice", response_class=HTMLResponse)
def index(request: Request, session: DatabaseSession):
    return page(request, session, VoiceTestForm(language=studio_settings().content_language or "pt-BR"))


@router.get("/voice/tests", response_class=HTMLResponse)
def tests(request: Request, session: DatabaseSession):
    return templates.TemplateResponse(request, "voice/_tests.html", {"tests": ListVoiceTests(session).execute()})


@router.post("/voice")
def create(request: Request, session: DatabaseSession, text: str = Form(""), language: str = Form("pt-BR"),
           voice: str = Form(""), reference_text: str = Form(""), engines: list[str] = Form([]),
           reference: UploadFile | None = File(None)):
    has_reference = reference is not None and bool(reference.filename) and bool(reference.size)
    form = VoiceTestForm(text, language, voice, reference_text, engines,
                         reference.file if has_reference else None,
                         (reference.content_type or "") if has_reference else "")
    try:
        RequestVoiceTest(session).execute(form)
    except InvalidVoiceTest as error:
        return page(request, session, form, str(error), 422)
    return redirect_with_flash(request, "/voice", "Teste de voz na fila: as vozes aparecem abaixo quando ficarem prontas.")


@router.get("/voice/{job_id}/{engine}")
def audio(job_id: int, engine: str, session: DatabaseSession):
    try:
        stream = OpenVoiceAudio(session).execute(job_id, engine)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    return StreamingResponse(stream.chunks, media_type=stream.content_type,
                             headers={"Content-Length": str(stream.content_length)})
