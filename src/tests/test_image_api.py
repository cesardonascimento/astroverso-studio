import base64
import json
from decimal import Decimal
from io import BytesIO

import httpx
import pytest
from PIL import Image

from app.ai.image_api import GeminiImages, ImageApiRequest, ImageApiUnavailable
from app.services.settings import studio_settings


def png_base64(color: str = "#22AA66") -> str:
    buffer = BytesIO()
    Image.new("RGB", (32, 18), color).save(buffer, "PNG")
    return base64.b64encode(buffer.getvalue()).decode()


def gemini(answer, api_key: str = "chave-falsa", model: str = "gemini-nano-banana-2.1") -> GeminiImages:
    return GeminiImages(api_key, model, httpx.MockTransport(answer))


def test_gemini_client_sends_prompt_and_references_and_charges_the_official_price():
    seen = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"steps": [{"type": "thinking"}, {"type": "model_output", "content": [
            {"type": "text", "text": "aqui"}, {"type": "image", "mime_type": "image/png", "data": png_base64()}]}]})

    reference = Image.new("RGB", (8, 8), "#FF0000")
    result = gemini(answer).execute(ImageApiRequest("a wooden table", [reference]))
    body = json.loads(seen[0].content)
    assert seen[0].url == "https://generativelanguage.googleapis.com/v1beta/interactions"
    assert seen[0].headers["x-goog-api-key"] == "chave-falsa"
    assert body["model"] == "gemini-nano-banana-2.1" and body["input"][0] == {"type": "text", "text": "a wooden table"}
    assert body["input"][1]["type"] == "image" and body["input"][1]["mime_type"] == "image/jpeg"
    assert body["response_format"] == {"type": "image", "aspect_ratio": "16:9", "image_size": "2K"}
    assert result.image.size == (32, 18) and result.cost_usd == Decimal("0.0504")
    assert result.model == "gemini-nano-banana-2.1"


def test_gemini_client_errors_become_unavailable():
    refused = gemini(lambda request: httpx.Response(400, json={"error": {"message": "chave inválida"}}))
    with pytest.raises(ImageApiUnavailable, match="400"):
        refused.execute(ImageApiRequest("x"))
    empty = gemini(lambda request: httpx.Response(200, json={"steps": [{"type": "model_output", "content": [
        {"type": "text", "text": "não posso"}]}]}))
    with pytest.raises(ImageApiUnavailable, match="não devolveu imagem"):
        empty.execute(ImageApiRequest("x"))
    with pytest.raises(ImageApiUnavailable, match="chave"):
        gemini(lambda request: httpx.Response(200), api_key="").execute(ImageApiRequest("x"))


def test_the_image_api_comes_from_the_settings(monkeypatch):
    from app.dependencies import image_api

    config = studio_settings()
    monkeypatch.setattr(config, "image_api", "off")
    monkeypatch.setattr(config, "gemini_api_key", "chave-falsa")
    assert image_api() is None
    monkeypatch.setattr(config, "image_api", "nano-banana")
    monkeypatch.setattr(config, "image_api_model", "gemini-3-pro-image")
    assert image_api().model == "gemini-3-pro-image"
    monkeypatch.setattr(config, "image_api_model", "modelo-que-nao-existe")
    assert image_api().model == "gemini-nano-banana-2.1"
    monkeypatch.setattr(config, "gemini_api_key", "")
    assert image_api() is None
