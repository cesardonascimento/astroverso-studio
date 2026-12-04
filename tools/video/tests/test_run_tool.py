import pytest

from video_service.run_tool import RefusedCommand, RunTool


def test_only_ffmpeg_and_ffprobe_inside_the_work_dir(tmp_path):
    runner = RunTool(tmp_path)
    with pytest.raises(RefusedCommand, match="programa"):
        runner.execute("sh", ["-c", "true"], None)
    with pytest.raises(RefusedCommand, match="fora"):
        runner.execute("ffmpeg", ["-i", "/etc/passwd"], None)
    with pytest.raises(RefusedCommand, match="fora"):
        runner.execute("ffmpeg", ["-version"], str(tmp_path / ".." / ".."))


def test_ffmpeg_and_ffprobe_really_run(tmp_path):
    runner = RunTool(tmp_path)
    video = tmp_path / "teste.mp4"
    made = runner.execute("ffmpeg", ["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x90:duration=1",
                                     "-pix_fmt", "yuv420p", str(video)], str(tmp_path))
    assert made.returncode == 0 and video.exists()
    probe = runner.execute("ffprobe", ["-v", "error", "-show_entries", "stream=width", "-of", "csv=p=0", "teste.mp4"],
                           str(tmp_path))
    assert probe.stdout.strip() == "160"
    failed = runner.execute("ffmpeg", ["-v", "error", "-i", str(tmp_path / "falta.mp4")], None)
    assert failed.returncode != 0 and "falta.mp4" in failed.stderr


def test_subtitle_fonts_are_installed():
    import subprocess
    fonts = subprocess.run(["fc-list"], capture_output=True, text=True).stdout
    assert "Montserrat" in fonts and "DejaVu Sans" in fonts
