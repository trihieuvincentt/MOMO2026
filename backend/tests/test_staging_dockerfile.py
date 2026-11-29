from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_staging_image_excludes_paddleocr_and_uses_gemini_ocr_fallback():
    dockerfile = (ROOT / "Dockerfile.staging").read_text(encoding="utf-8")

    assert "--extra ocr" not in dockerfile
    assert "--extra browser" in dockerfile
    assert "OCR_ENGINE=gemini_vision" in dockerfile
    assert "paddleocr" not in dockerfile.lower()
