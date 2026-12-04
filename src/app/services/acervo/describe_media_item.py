import shutil
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai.claude import ImageInput
from app.ai.transcribe import TranscriptionUnavailable
from app.config import CONTENT_DIR
from app.services.settings import studio_settings
from app.dependencies import acervo_describer, transcribe_audio
from app.lib.content import ReadMarkdown
from app.lib.ffmpeg import ExtractAudio, ExtractFrames, ProbeVideo
from app.models import MediaItem, MediaState
from app.services.acervo.fetch_media_file import fetch_media_file
from app.services.acervo.find_moments import AUTOMATIC_MAX_SECONDS, FindMoments, has_moments
from app.services.acervo.request_description import DESCRIBE_STEP
from app.services.costs import RecordLlmCall

VIDEO_FRAMES = 4
MAX_TRANSCRIPT_SECONDS = 60
KIND_NAMES = {"video": "vídeo", "image": "imagem", "audio": "áudio"}


class MediaDescription(BaseModel):
    title: str
    description: str
    tags: list[str]


class DescribeMediaItem:
    def __init__(self, session: Session, workspace: Path):
        self.session = session
        self.workspace = workspace

    def execute(self, item: MediaItem) -> str:
        folder = self.workspace / "acervo" / str(item.id)
        shutil.rmtree(folder, ignore_errors=True)
        try:
            return self._describe(item, folder)
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def _describe(self, item: MediaItem, folder: Path) -> str:
        source = fetch_media_file(item, folder)
        probe = ProbeVideo().execute(source)
        item.size = source.stat().st_size
        item.duration = round(probe.duration, 2) if probe.duration and item.kind != "image" else None
        item.width, item.height = (probe.width, probe.height) if probe.width else (None, None)
        times = self._frame_times(item)
        frames = ExtractFrames().execute(source, folder / "quadros", times) if times else []
        item.transcript = self._transcript(item, source, folder, bool(probe.audio_codec))
        result = acervo_describer().execute(self._system(), self._user(item, times),
                                            MediaDescription, images=[ImageInput(frame.read_bytes())
                                                                      for frame in frames])
        RecordLlmCall(self.session).execute(None, DESCRIBE_STEP, result.usage, media_item=item)
        item.title = result.value.title.strip()[:300]
        item.description = result.value.description.strip()
        item.tags = sorted({tag.strip().lower() for tag in result.value.tags if tag.strip()})
        if not has_moments(item):
            item.moments = []
        elif item.duration <= AUTOMATIC_MAX_SECONDS:
            item.moments = FindMoments(self.session).execute(item, source, folder)
        item.state = MediaState.DONE
        item.last_error = None
        item.described_at = datetime.now(timezone.utc)
        return item.title

    def _frame_times(self, item: MediaItem) -> list[float]:
        if item.kind == "image":
            return [0.0]
        if item.kind == "video" and item.duration:
            return [item.duration * (index + 0.5) / VIDEO_FRAMES for index in range(VIDEO_FRAMES)]
        return []

    def _transcript(self, item: MediaItem, source: Path, folder: Path, has_audio: bool) -> str:
        if item.kind == "image" or not has_audio:
            return ""
        audio = ExtractAudio().execute(source, folder / "audio.wav", MAX_TRANSCRIPT_SECONDS)
        try:
            transcript = transcribe_audio().execute(audio, None)
        except TranscriptionUnavailable:
            return ""
        return " ".join(word.text for word in transcript.words).strip()

    def _system(self) -> str:
        return ReadMarkdown().execute(CONTENT_DIR / "acervo" / "describe.md").body

    def _user(self, item: MediaItem, times: list[float]) -> str:
        lines = [f"Idioma da ficha: {studio_settings().content_language}", f"Arquivo: {item.path}",
                 f"Tipo: {KIND_NAMES.get(item.kind, item.kind)}"]
        if item.duration:
            lines.append(f"Duração: {item.duration:.1f} s")
        if item.width:
            lines.append(f"Resolução: {item.width}x{item.height}")
        if times and item.kind == "video":
            lines.append("Quadros nos tempos: " + ", ".join(f"{time:.1f} s" for time in times))
        if item.kind != "image":
            limit = f" (primeiros {MAX_TRANSCRIPT_SECONDS} s)" if (item.duration or 0) > MAX_TRANSCRIPT_SECONDS else ""
            lines.append(f"Fala transcrita{limit}: {item.transcript or '(sem fala)'}")
        return "\n".join(lines)
