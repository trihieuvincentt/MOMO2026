from types import SimpleNamespace

from backend.app.services.conversation_screenshot import ConversationScreenshotService


def test_uppercase_http_scheme_is_normalized_without_duplication():
    calls = []
    extraction = SimpleNamespace(
        status="success",
        messages=[SimpleNamespace(index=0, sender="A", text="HTTPS://example.com/", urls=[])],
        indicators=[], limitations=[],
    )

    ConversationScreenshotService(website_analyze=lambda url: calls.append(url)).analyze(extraction)

    assert calls == ["https://example.com/"]


def test_unavailable_website_result_is_not_marked_analyzed():
    extraction = SimpleNamespace(
        status="success",
        messages=[SimpleNamespace(index=0, sender="A", text="https://example.com/", urls=[])],
        indicators=[], limitations=[],
    )

    report = ConversationScreenshotService(
        website_analyze=lambda url: {"status": "unavailable", "limitations": ["Browser unavailable"]}
    ).analyze(extraction)

    assert report["detected_urls"][0]["status"] == "unavailable"
    assert report["website_investigations"][0]["status"] == "unavailable"
