import json
from dataclasses import dataclass
from pathlib import Path

from app.lib.ffmpeg.run_command import FFmpegError, run_tool


@dataclass
class VideoProbe:
    width: int
    height: int
    duration: float
    video_codec: str | None
    pixel_format: str | None
    audio_codec: str | None


class ProbeVideo:
    def execute(self, path: Path) -> VideoProbe:
        result = run_tool(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)])
        if result.returncode != 0:
            raise FFmpegError(f"ffprobe falhou ({result.returncode}): {result.stderr[-3000:]}")
        data = json.loads(result.stdout)
        video = next((stream for stream in data["streams"] if stream["codec_type"] == "video"), {})
        audio = next((stream for stream in data["streams"] if stream["codec_type"] == "audio"), {})
        return VideoProbe(width=int(video.get("width", 0)), height=int(video.get("height", 0)),
                          duration=float(data["format"].get("duration", 0)), video_codec=video.get("codec_name"),
                          pixel_format=video.get("pix_fmt"), audio_codec=audio.get("codec_name"))
