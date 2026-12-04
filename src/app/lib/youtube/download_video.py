from pathlib import Path

import httpx

from app.lib.youtube.video_info import VideoInfo

DOWNLOAD_TIMEOUT = httpx.Timeout(3600, connect=5)


class DownloadFailed(RuntimeError):
    pass


class DownloadVideo:
    def __init__(self, url: str, cookies_file: str = "", transport: httpx.BaseTransport | None = None):
        self.url = url
        self.cookies_file = cookies_file
        self.transport = transport

    def execute(self, url: str, directory: Path) -> VideoInfo:
        cookies = Path(self.cookies_file).read_text(encoding="utf-8") if self.cookies_file else ""
        payload = {"url": url, "folder": str(directory), "cookies": cookies}
        try:
            with httpx.Client(base_url=self.url, timeout=DOWNLOAD_TIMEOUT, transport=self.transport) as client:
                response = client.post("/download", json=payload)
        except httpx.TransportError as error:
            raise DownloadFailed(f"a ferramenta de download não respondeu ({error})") from error
        if response.status_code != 200:
            raise DownloadFailed(f"o download falhou: {response.json().get('detail', response.text)}")
        info = response.json()
        return VideoInfo(id=info["id"], title=info["title"], channel=info["channel"], duration_s=info["duration_s"],
                         language=info["language"], path=Path(info["path"]),
                         automatic_captions=info["automatic_captions"], subtitles=info["subtitles"])
