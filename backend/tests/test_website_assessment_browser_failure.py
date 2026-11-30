import pytest

from backend.app.api.routes import websites
from backend.app.main import app
from fastapi.testclient import TestClient


client = TestClient(app)


def test_browser_failure_returns_inconclusive_assessment(monkeypatch):
    class BrokenService:
        def analyze(self, url, **kwargs):
            raise websites.BrowserSnapshotError("browser snapshot failed")

    monkeypatch.setattr(websites, "get_website_investigation_service", lambda: BrokenService())
    response = client.post("/api/v1/websites/analyze", json={"url": "https://example.com"})
    assert response.status_code == 200
    body = response.json()
    assert body["security_assessment"]["verdict"] == "INCONCLUSIVE"
    assert body["investigation_coverage"]["domain_analysis"] == "error"
