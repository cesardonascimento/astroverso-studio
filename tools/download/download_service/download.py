import tempfile
from pathlib import Path

import yt_dlp

FORMAT = ("bv*[height<=1080][vcodec^=avc1]+ba[ext=m4a]/bv*[height<=1080][ext=mp4]+ba[ext=m4a]"
          "/bv*[height<=1080]+ba/b[height<=1080]/b")


class RefusedFolder(ValueError):
    pass


class DownloadFailed(RuntimeError):
    pass


class Download:
    def __init__(self, work_dir: Path):
        self.work_dir = work_dir.resolve()

    def execute(self, url: str, folder: str, cookies: str = "") -> dict:
        directory = Path(folder).resolve()
        if self.work_dir not in directory.parents:
            raise RefusedFolder(f"pasta fora de {self.work_dir}: {folder}")
        directory.mkdir(parents=True, exist_ok=True)
        options = {"quiet": True, "no_warnings": True, "noprogress": True, "format": FORMAT,
                   "merge_output_format": "mp4", "outtmpl": str(directory / "source.%(ext)s")}
        with tempfile.NamedTemporaryFile("w", suffix=".txt") as cookie_file:
            if cookies:
                cookie_file.write(cookies)
                cookie_file.flush()
                options["cookiefile"] = cookie_file.name
            try:
                with yt_dlp.YoutubeDL(options) as ydl:
                    info = ydl.sanitize_info(ydl.extract_info(url, download=True))
            except yt_dlp.utils.DownloadError as error:
                raise DownloadFailed(str(error)) from error
        path = next(directory.glob("source.mp4"), None) or next(directory.glob("source.*"))
        return {"id": info.get("id", ""), "title": info.get("title", ""),
                "channel": info.get("channel") or info.get("uploader") or "",
                "duration_s": float(info.get("duration") or 0), "language": info.get("language"), "path": str(path),
                "automatic_captions": info.get("automatic_captions") or {}, "subtitles": info.get("subtitles") or {}}
