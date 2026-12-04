import shutil
import subprocess

import pytest
import yt_dlp

from download_service.download import Download, DownloadFailed, RefusedFolder


def test_folder_must_be_inside_the_work_dir(tmp_path):
    with pytest.raises(RefusedFolder):
        Download(tmp_path).execute("https://example.com/v", "/etc")
    with pytest.raises(RefusedFolder):
        Download(tmp_path).execute("https://example.com/v", str(tmp_path))


def test_downloads_and_describes_the_video(tmp_path, monkeypatch):
    seen = {}

    class FakeYoutubeDL:
        def __init__(self, options):
            seen.update(options)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download):
            open(seen["outtmpl"].replace("%(ext)s", "mp4"), "wb").close()
            seen["cookies"] = open(seen["cookiefile"]).read()
            return {"id": "abc", "title": "Vídeo", "uploader": "Canal", "duration": 61, "language": "pt",
                    "automatic_captions": {"pt-orig": [{"ext": "json3", "url": "u"}]}}

        def sanitize_info(self, info):
            return info

    monkeypatch.setattr(yt_dlp, "YoutubeDL", FakeYoutubeDL)
    info = Download(tmp_path).execute("https://youtu.be/abc", str(tmp_path / "job" / "download"), "# cookies")
    assert info["path"].endswith("job/download/source.mp4") and info["channel"] == "Canal"
    assert info["duration_s"] == 61.0 and info["automatic_captions"]["pt-orig"][0]["url"] == "u"
    assert seen["cookies"] == "# cookies" and seen["merge_output_format"] == "mp4"


def test_a_failed_download_is_reported(tmp_path, monkeypatch):
    class Broken:
        def __init__(self, options):
            pass

        def __enter__(self):
            raise yt_dlp.utils.DownloadError("Video unavailable")

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(yt_dlp, "YoutubeDL", Broken)
    with pytest.raises(DownloadFailed, match="unavailable"):
        Download(tmp_path).execute("https://youtu.be/x", str(tmp_path / "d"))


def test_ffmpeg_and_deno_are_installed():
    assert shutil.which("ffmpeg") and shutil.which("ffprobe") and shutil.which("deno")
    assert subprocess.run(["deno", "--version"], capture_output=True).returncode == 0
