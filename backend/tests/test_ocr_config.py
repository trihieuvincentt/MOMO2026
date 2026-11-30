from backend.app.api.routes.ocr import get_ocr_engine


def test_ocr_route_constructs_only_gemini_engine(monkeypatch):
    monkeypatch.setenv("GEMINI_ENABLED", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    engine = get_ocr_engine()

    assert engine is not None
    assert engine.__class__.__name__ == "GeminiVisionExtractor"


def test_ocr_route_returns_no_engine_when_gemini_disabled(monkeypatch):
    monkeypatch.setenv("GEMINI_ENABLED", "false")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    assert get_ocr_engine() is None
