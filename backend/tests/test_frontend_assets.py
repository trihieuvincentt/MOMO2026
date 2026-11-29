from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_frontend_contains_conversation_screenshot_workflow():
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "frontend" / "app.js").read_text(encoding="utf-8")

    assert 'data-tab="conversation"' in html
    assert 'id="conversation-image-input"' in html
    assert "analyze-screenshot" in js
    assert "detected_urls" in js
    assert "website_investigations" in js
    assert "Homepage visual analysis" in js
    assert "detected_brands" in js
    assert "sensitive_data_requested" in js
    assert "overall_assessment" in js
    assert "action_warning" in js
