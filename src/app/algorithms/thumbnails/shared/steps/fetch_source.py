import json
from pathlib import Path

from app.algorithms.base import StepFailed
from app.algorithms.thumbnails.base import ThumbnailContext, ThumbnailStep
from app.algorithms.thumbnails.shared.files import thumbnail_dir
from app.dependencies import download_video
from app.lib.ffmpeg import ProbeVideo
from app.models import MediaItem
from app.services.acervo.fetch_media_file import fetch_media_file


class LocalVideo:
    def execute(self, context: ThumbnailContext) -> Path:
        found = sorted(thumbnail_dir(context.workspace, context.thumbnail.id).glob("video.*"))
        return found[0] if found else FetchSource().download(context)


class FetchSource(ThumbnailStep):
    name = "fetch"
    label = "Vídeo"

    def execute(self, context: ThumbnailContext) -> str:
        video = self.download(context)
        duration = ProbeVideo().execute(video).duration or 0
        thumbnail = context.thumbnail
        thumbnail.source = {**thumbnail.source, "duration_s": round(duration, 2)}
        return f"{thumbnail.title or video.name} ({duration / 60:.0f} min)"

    def download(self, context: ThumbnailContext) -> Path:
        thumbnail = context.thumbnail
        directory = thumbnail_dir(context.workspace, thumbnail.id)
        directory.mkdir(parents=True, exist_ok=True)
        if thumbnail.source.get("kind") == "acervo":
            return self._from_acervo(context, directory)
        return self._from_youtube(context, directory)

    def _from_acervo(self, context: ThumbnailContext, directory: Path) -> Path:
        item = context.session.get(MediaItem, context.thumbnail.source.get("media_item_id"))
        if item is None:
            raise StepFailed("o vídeo do acervo não existe mais")
        downloaded = fetch_media_file(item, directory / "download")
        video = directory / f"video{downloaded.suffix}"
        downloaded.replace(video)
        context.thumbnail.title = context.thumbnail.title or item.title or Path(item.path).stem
        return video

    def _from_youtube(self, context: ThumbnailContext, directory: Path) -> Path:
        thumbnail = context.thumbnail
        info = download_video().execute(thumbnail.source["url"], directory / "download")
        video = directory / "video.mp4"
        info.path.replace(video)
        (directory / "captions.json").write_text(
            json.dumps({"automatic": info.automatic_captions, "manual": info.subtitles}), encoding="utf-8")
        thumbnail.title = thumbnail.title or info.title
        thumbnail.source = {**thumbnail.source, "id": info.id, "language": info.language, "channel": info.channel}
        return video
