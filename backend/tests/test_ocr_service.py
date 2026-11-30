from backend.app.schemas.ocr import OCRSource
from backend.app.services.ocr_service import extract_text_from_image


class SuccessfulGeminiVision:
    def __init__(self):
        self.received = []

    def extract(self, image_bytes, language_hint=None):
        self.received.append(image_bytes)
        return {"text": "Gemini extracted text", "warnings": ["Some text may be uncertain"]}


def test_ocr_service_uses_gemini_vision(tmp_path):
    image = b"test-image-bytes"
    gemini = SuccessfulGeminiVision()

    result = extract_text_from_image(
        image,
        filename="sample.png",
        language_hint="vi",
        temp_dir=tmp_path,
        gemini_engine=gemini,
        image_validator=lambda data: ("image/png", 10, 10),
    )

    assert result.ocr_source == OCRSource.GEMINI_VISION
    assert result.extracted_text == "Gemini extracted text"
    assert gemini.received == [image]


def test_ocr_service_returns_manual_entry_warning_when_gemini_unavailable(tmp_path):
    result = extract_text_from_image(
        b"test-image-bytes",
        filename="sample.png",
        language_hint=None,
        temp_dir=tmp_path,
        gemini_engine=None,
        image_validator=lambda data: ("image/png", 10, 10),
    )

    assert result.status == "unavailable"
    assert any("manual" in warning.lower() for warning in result.warnings)


def test_ocr_rejects_invalid_image_before_gemini_call(tmp_path):
    gemini = SuccessfulGeminiVision()

    try:
        extract_text_from_image(
            b"not-an-image",
            filename="bad.png",
            language_hint=None,
            temp_dir=tmp_path,
            gemini_engine=gemini,
            image_validator=lambda data: (_ for _ in ()).throw(ValueError("Invalid image content")),
        )
    except ValueError as exc:
        assert "image" in str(exc).lower()
    else:
        raise AssertionError("invalid image should be rejected")

    assert gemini.received == []
