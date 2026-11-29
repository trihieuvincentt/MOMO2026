import base64
import json

import pytest

from backend.app.adapters.gemini_conversation import GeminiConversationExtractor


def _response(payload: dict) -> bytes:
    return json.dumps({"candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}]}).encode()


def test_extractor_preserves_message_order_and_structured_fields():
    seen = {}

    def transport(method, endpoint, headers, body, timeout):
        seen["body"] = body
        return 200, _response(
            {
                "messages": [
                    {"index": 0, "sender": "Person A", "text": "Hello", "urls": []},
                    {"index": 1, "sender": "Person B", "text": "Visit https://example.com", "urls": ["https://example.com"]},
                ],
                "indicators": [
                    {"category": "external_link", "description": "A link is present", "confidence": 0.8, "message_indexes": [1]}
                ],
                "limitations": ["Sender identity is inferred from layout."],
            }
        )

    extractor = GeminiConversationExtractor("secret-key", transport=transport)
    result = extractor.extract(b"image-bytes", mime_type="image/jpeg", language_hint="vi")

    assert [message.text for message in result.messages] == ["Hello", "Visit https://example.com"]
    assert result.messages[1].sender == "Person B"
    assert result.messages[1].urls == ["https://example.com"]
    assert result.indicators[0].confidence == 0.8
    assert result.limitations == ["Sender identity is inferred from layout."]
    request = json.loads(seen["body"])
    inline = request["contents"][0]["parts"][1]["inline_data"]
    assert inline["mime_type"] == "image/jpeg"
    assert base64.b64decode(inline["data"]) == b"image-bytes"
    assert "secret-key" not in json.dumps(request)


def test_extractor_rejects_malformed_structured_response_without_provider_payload():
    def transport(*args):
        return 200, b'{"candidates": []}'

    extractor = GeminiConversationExtractor("secret-key", transport=transport)

    with pytest.raises(ValueError, match="structured JSON") as error:
        extractor.extract(b"image", mime_type="image/png")

    assert "secret-key" not in str(error.value)
    assert "candidates" not in str(error.value)


def test_extractor_rejects_unsupported_mime_type():
    extractor = GeminiConversationExtractor("secret-key", transport=lambda *args: (200, b"{}"))

    with pytest.raises(ValueError, match="PNG and JPEG"):
        extractor.extract(b"image", mime_type="image/webp")
