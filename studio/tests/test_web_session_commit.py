from fastapi.testclient import TestClient

from app.config import settings


def test_session_is_committed_before_the_redirect_is_sent(session):
    from app.controllers.database import database
    from app.main import app

    order = []

    def test_database():
        yield session
        session.commit()
        order.append("commit")

    async def recording_app(scope, receive, send):
        async def recording_send(message):
            if message["type"] == "http.response.start":
                order.append("response")
            await send(message)

        await app(scope, receive, recording_send)

    app.dependency_overrides[database] = test_database
    try:
        client = TestClient(recording_app)
        client.post("/login", data={"password": settings().studio_password})
        order.clear()
        response = client.post("/generations", data={
            "algorithm": "corte", "input.url": "https://youtu.be/x", "network": "tiktok", "strategy.tiktok": "auto"},
            follow_redirects=False)
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 303 and order == ["commit", "response"]
