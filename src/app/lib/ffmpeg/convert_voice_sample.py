from pathlib import Path

from app.lib.ffmpeg.run_command import run_command

VOICE_SAMPLE_RATE = 24000
VOICE_SAMPLE_SECONDS = 20


class ConvertVoiceSample:
    def execute(self, source: Path, destination: Path) -> Path:
        run_command(["ffmpeg", "-y", "-v", "error", "-i", str(source), "-t", str(VOICE_SAMPLE_SECONDS), "-ac", "1",
                     "-ar", str(VOICE_SAMPLE_RATE), "-c:a", "pcm_s16le", str(destination)])
        return destination
