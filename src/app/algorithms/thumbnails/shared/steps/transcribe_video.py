import json
from pathlib import Path

from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailStep
from app.algorithms.thumbnails.shared.files import thumbnail_dir, thumbnail_key
from app.algorithms.thumbnails.shared.steps.fetch_source import LocalVideo
from app.config import settings
from app.dependencies import download_file, transcribe_audio, upload_file
from app.lib.ffmpeg import ExtractAudio, ProbeVideo
from app.lib.media import Word
from app.lib.youtube import FetchCaptions, VideoInfo

TRANSCRIPT = "transcript.json"


def load_transcript(context: ThumbnailContext) -> list[Word]:
    local = thumbnail_dir(context.workspace, context.thumbnail.id) / TRANSCRIPT
    if not local.exists():
        download_file().execute(thumbnail_key(context.thumbnail.id, TRANSCRIPT), local)
    return [Word.from_dict(item) for item in json.loads(local.read_text(encoding="utf-8"))]


class TranscribeVideo(ThumbnailStep):
    name = "transcribe"
    label = "Transcrição"

    def execute(self, context: ThumbnailContext) -> str:
        directory = thumbnail_dir(context.workspace, context.thumbnail.id)
        origin, words = self._from_captions(context, directory) or self._from_whisper(context, directory)
        local = directory / TRANSCRIPT
        local.write_text(json.dumps([word.to_dict() for word in words], ensure_ascii=False), encoding="utf-8")
        upload_file().execute(local, thumbnail_key(context.thumbnail.id, TRANSCRIPT), "application/json")
        context.thumbnail.source = {**context.thumbnail.source, "transcript_source": origin}
        return f"{len(words)} palavras ({origin})" if words else "sem fala"

    def _from_captions(self, context: ThumbnailContext, directory: Path) -> tuple[str, list[Word]] | None:
        captions_file = directory / "captions.json"
        if not captions_file.exists():
            return None
        captions = json.loads(captions_file.read_text(encoding="utf-8"))
        source = context.thumbnail.source
        video = VideoInfo(id=source.get("id", ""), title="", channel="", duration_s=0,
                          language=source.get("language"), path=directory,
                          automatic_captions=captions["automatic"], subtitles=captions["manual"])
        found = FetchCaptions().execute(video)
        return (found.source, found.words) if found else None

    def _from_whisper(self, context: ThumbnailContext, directory: Path) -> tuple[str, list[Word]]:
        video = LocalVideo().execute(context)
        if not ProbeVideo().execute(video).audio_codec:
            return "sem áudio", []
        audio = ExtractAudio().execute(video, directory / "audio16k.wav")
        words = transcribe_audio().execute(audio, context.thumbnail.source.get("language"))
        audio.unlink(missing_ok=True)
        return f"whisper:{settings().whisper_model}", words
