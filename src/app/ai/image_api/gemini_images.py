import base64
from decimal import Decimal
from io import BytesIO

import httpx
from PIL import Image

from app.ai.image_api.image_api import ImageApiRequest, ImageApiResult, ImageApiUnavailable

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
GEMINI_REVISION = "2026-05-20"
GEMINI_TIMEOUT = httpx.Timeout(180, connect=10)
GEMINI_PRICES = {
    "gemini-nano-banana-2.1": {"1K": Decimal("0.0336"), "2K": Decimal("0.0504"), "4K": Decimal("0.113")},
    "gemini-3.1-flash-image": {"1K": Decimal("0.067"), "2K": Decimal("0.101"), "4K": Decimal("0.151")},
    "gemini-3-pro-image": {"1K": Decimal("0.134"), "2K": Decimal("0.134"), "4K": Decimal("0.24")},
}


class GeminiImages:
    def __init__(self, api_key: str, model: str, transport: httpx.BaseTransport | None = None):
        self.api_key = api_key
        self.model = model
        self.transport = transport

    def execute(self, request: ImageApiRequest) -> ImageApiResult:
        if not self.api_key:
            raise ImageApiUnavailable("falta a chave da API do Gemini nas Configurações")
        body = {"model": self.model,
                "input": [{"type": "text", "text": request.prompt}] + [self._image(picture)
                                                                       for picture in request.references],
                "response_format": {"type": "image", "aspect_ratio": request.aspect_ratio,
                                    "image_size": request.size}}
        headers = {"x-goog-api-key": self.api_key, "Api-Revision": GEMINI_REVISION}
        try:
            with httpx.Client(timeout=GEMINI_TIMEOUT, transport=self.transport) as client:
                response = client.post(GEMINI_URL, json=body, headers=headers)
        except httpx.TransportError as error:
            raise ImageApiUnavailable(f"o Gemini não respondeu ({error})") from error
        if response.status_code >= 400:
            raise ImageApiUnavailable(f"o Gemini recusou o pedido ({response.status_code}): {response.text[:300]}")
        data = self._image_data(response.json())
        if data is None:
            raise ImageApiUnavailable("o Gemini não devolveu imagem (o pedido pode ter sido barrado pelos filtros)")
        image = Image.open(BytesIO(base64.b64decode(data)))
        image.load()
        cost = GEMINI_PRICES.get(self.model, {}).get(request.size.upper(), Decimal(0))
        return ImageApiResult(image, self.model, cost)

    def _image(self, picture: Image.Image) -> dict:
        buffer = BytesIO()
        picture.convert("RGB").save(buffer, "JPEG", quality=92)
        return {"type": "image", "mime_type": "image/jpeg", "data": base64.b64encode(buffer.getvalue()).decode()}

    def _image_data(self, body: dict) -> str | None:
        for step in body.get("steps") or []:
            if step.get("type") != "model_output":
                continue
            for block in step.get("content") or []:
                if block.get("type") == "image" and block.get("data"):
                    return block["data"]
        output = body.get("output_image") or {}
        return output.get("data")
