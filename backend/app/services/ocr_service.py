import io
from pathlib import Path

from PIL import Image, UnidentifiedImageError

_ALLOWED_FORMATS = {
    "PNG": ("image/png", b"\x89PNG\r\n\x1a\n"),
    "JPEG": ("image/jpeg", b"\xff\xd8\xff"),
}


def validate_image_bytes(
    image_bytes: bytes,
    *,
    max_bytes: int = 5 * 1024 * 1024,
    max_pixels: int = 20_000_000,
) -> tuple[str, int, int]:
    if not image_bytes:
        raise ValueError("Image is empty")
    if len(image_bytes) > max_bytes:
        raise ValueError("Image exceeds the maximum byte size")
    try:
        with Image.open(io.BytesIO(image_bytes)) as image:
            image_format = image.format
            width, height = image.size
            image.verify()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValueError("Invalid image content") from exc
    if image_format not in _ALLOWED_FORMATS:
        raise ValueError("Only PNG and JPEG images are allowed")
    mime_type, signature = _ALLOWED_FORMATS[image_format]
    if not image_bytes.startswith(signature):
        raise ValueError("Image signature does not match its content")
    if width <= 0 or height <= 0 or width * height > max_pixels:
        raise ValueError("Image dimensions exceed the allowed pixel limit")
    return mime_type, width, height


def extract_text_from_image(
    image_bytes: bytes,
    *,
    filename: str,
    language_hint: str | None,
    temp_dir: Path,
    gemini_engine,
    image_validator=validate_image_bytes,
):
    from uuid import uuid4

    from backend.app.schemas.ocr import OCRExtraction, OCRSource, OCRStatus

    image_validator(image_bytes)
    extraction_id = f"ocr-{uuid4().hex[:12]}"
    if gemini_engine is None:
        return OCRExtraction(
            id=extraction_id,
            extracted_text="",
            warnings=["Gemini Vision OCR is unavailable. Enter or paste the text manually."],
            status=OCRStatus.UNAVAILABLE,
            ocr_source=OCRSource.NONE,
        )

    result = gemini_engine.extract(image_bytes, language_hint)
    if isinstance(result, dict):
        text = str(result.get("text", ""))
        warnings = list(result.get("warnings", []))
        notice = result.get("provider_notice")
    else:
        text = str(result.text)
        warnings = list(getattr(result, "warnings", []))
        notice = getattr(result, "provider_notice", None)
    if not text.strip():
        warnings.append("No readable text was extracted. Enter or paste the text manually.")
    return OCRExtraction(
        id=extraction_id,
        extracted_text=text,
        warnings=warnings,
        status=OCRStatus.SUCCESS,
        ocr_source=OCRSource.GEMINI_VISION,
        provider_notice=notice or "This image was sent to Gemini for text extraction only.",
    )
