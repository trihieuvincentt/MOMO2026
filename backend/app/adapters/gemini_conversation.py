import base64
import json
from collections.abc import Callable

from backend.app.adapters.gemini import GeminiProviderError, _http_transport
from backend.app.schemas.conversation_screenshot import (
    ConversationExtraction,
)


class GeminiConversationExtractor:
    def __init__(
        self,
        api_key: str,
        *,
        model_name: str = "gemini-3.8-flash",
        timeout_seconds: float = 20.0,
        transport: Callable = _http_transport,
    ) -> None:
        if not api_key or not api_key.strip():
            raise ValueError("Gemini API key is required")
        self._api_key = api_key.strip()
        self._model_name = model_name
        self.model_name = model_name
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    def extract(
        self,
        image_bytes: bytes,
        *,
        mime_type: str = "image/png",
        language_hint: str | None = None,
    ) -> ConversationExtraction:
        if mime_type not in {"image/png", "image/jpeg"}:
            raise ValueError("Conversation screenshots support PNG and JPEG images only")
        if not image_bytes:
            raise ValueError("Conversation screenshot is empty")
        endpoint = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._model_name}:generateContent?key={self._api_key}"
        )
        instruction = self._instruction(language_hint)
        body = json.dumps({
            "contents": [{"parts": [
                {"text": instruction},
                {"inline_data": {"mime_type": mime_type, "data": base64.b64encode(image_bytes).decode("ascii")}},
            ]}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
        }).encode()
        try:
            status, response_body = self._transport(
                "POST", endpoint,
                {"Content-Type": "application/json", "Accept": "application/json"},
                body, self._timeout_seconds,
            )
        except TimeoutError as exc:
            raise GeminiProviderError("Gemini conversation analysis timed out") from exc
        if status == 429 or status >= 500:
            raise GeminiProviderError(f"Gemini conversation provider unavailable (HTTP {status})")
        if status >= 400:
            raise GeminiProviderError(f"Gemini conversation request rejected (HTTP {status})")
        return self._parse_result(response_body)

    @staticmethod
    def _instruction(language_hint: str | None) -> str:
        return (
            "Analyze only visible conversation message bubbles in this image. Return JSON with keys "
            "messages, indicators, and limitations. Preserve message order. Use relative sender labels "
            "such as Person A and Person B when identities are not visible. Transcribe only visible text; "
            "do not infer missing text. For each message include index, sender, text, and visible URLs. "
            "For indicators include category, description, confidence from 0 to 1, and message_indexes. "
            "Record uncertainty in limitations. Do not claim a message or URL is definitively fraudulent. "
            f"Language hint: {language_hint or 'auto-detect'}."
        )

    @staticmethod
    def _parse_result(response_body: bytes) -> ConversationExtraction:
        try:
            payload = json.loads(response_body)
            text = payload["candidates"][0]["content"]["parts"][0]["text"]
            cleaned = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            return ConversationExtraction.model_validate(json.loads(cleaned))
        except Exception as exc:
            if isinstance(exc, GeminiProviderError):
                raise
            raise ValueError("Gemini conversation response was not structured JSON") from exc
