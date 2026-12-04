from fastapi.testclient import TestClient

from video_service import main


def test_health_and_run(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "WORK_DIR", tmp_path)
    client = TestClient(main.app)
    health = client.get("/health").json()
    assert health["ready"] and health["tool"] == "ffmpeg" and health["model"][0].isdigit()
    answer = client.post("/run", json={"tool": "ffprobe", "args": ["-version"], "cwd": str(tmp_path)}).json()
    assert answer["returncode"] == 0 and "ffprobe version" in answer["stdout"]
    assert client.post("/run", json={"tool": "rm", "args": ["-rf", "/"]}).status_code == 400
    assert client.post("/release").json() == {"released": False}
