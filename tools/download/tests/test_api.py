from fastapi.testclient import TestClient

from download_service import main


def test_health_and_refusals():
    client = TestClient(main.app)
    health = client.get("/health").json()
    assert health["ready"] and health["tool"] == "yt-dlp" and health["model"][:4].isdigit()
    assert client.post("/download", json={"url": "https://youtu.be/x", "folder": "/etc"}).status_code == 400
    assert client.post("/release").json() == {"released": False}
