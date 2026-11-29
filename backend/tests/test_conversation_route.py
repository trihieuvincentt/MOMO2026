from io import BytesIO
from types import SimpleNamespace

from fastapi.testclient import TestClient
from PIL import Image

import backend.app.api.routes.conversations as conversations_routes
from backend.app.main import app

client = TestClient(app)


def png_bytes():
    buffer = BytesIO()
    Image.new("RGB", (4, 4), "white").save(buffer, format="PNG")
    return buffer.getvalue()


def test_conversation_upload_returns_report_and_closes_extraction(monkeypatch):
    seen = {}

    class Extractor:
        def extract(self, image_bytes, **kwargs):
            seen["bytes"] = image_bytes
            return SimpleNamespace(messages=[], indicators=[], limitations=[], status="success")

    class Service:
        def analyze(self, extraction):
            seen["extraction"] = extraction
            return {"status": "success", "messages": [], "detected_urls": [], "website_investigations": []}

    monkeypatch.setattr(conversations_routes, "get_conversation_components", lambda: (Extractor(), Service()))
    response = client.post("/api/v1/conversations/analyze-screenshot", files={"image": ("chat.png", png_bytes(), "image/png")})

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert seen["bytes"]


def test_conversation_upload_rejects_oversized_file_before_extractor(monkeypatch):
    called = []
    monkeypatch.setattr(conversations_routes, "get_conversation_components", lambda: called.append(True))
    response = client.post(
        "/api/v1/conversations/analyze-screenshot",
        files={"image": ("chat.png", b"x" * (5 * 1024 * 1024 + 1), "image/png")},
    )

    assert response.status_code == 413
    assert called == []


def test_conversation_upload_rejects_invalid_image_before_extractor(monkeypatch):
    called = []
    monkeypatch.setattr(conversations_routes, "get_conversation_components", lambda: called.append(True))
    response = client.post(
        "/api/v1/conversations/analyze-screenshot",
        files={"image": ("chat.png", b"not-an-image", "image/png")},
    )

    assert response.status_code == 422
    assert called == []


def test_conversation_upload_rejects_misleading_declared_media_type(monkeypatch):
    called = []
    monkeypatch.setattr(conversations_routes, "get_conversation_components", lambda: called.append(True))
    response = client.post(
        "/api/v1/conversations/analyze-screenshot",
        files={"image": ("chat.png", png_bytes(), "image/jpeg")},
    )

    assert response.status_code == 422
    assert called == []


def test_malformed_gemini_extraction_returns_degraded_report(monkeypatch):
    class Extractor:
        def extract(self, image_bytes, **kwargs):
            raise ValueError("Gemini conversation response was not structured JSON")

    class Service:
        def analyze(self, extraction):
            return {"status": "degraded", "limitations": extraction.limitations, "website_investigations": []}

    monkeypatch.setattr(conversations_routes, "get_conversation_components", lambda: (Extractor(), Service()))
    response = client.post("/api/v1/conversations/analyze-screenshot", files={"image": ("chat.png", png_bytes(), "image/png")})

    assert response.status_code == 200
    assert response.json()["status"] == "degraded"
    assert response.json()["website_investigations"] == []
