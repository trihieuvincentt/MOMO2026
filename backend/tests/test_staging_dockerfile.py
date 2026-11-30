from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_staging_image_uses_browser_extra_without_legacy_ocr_dependency():
    dockerfile = (ROOT / "Dockerfile.staging").read_text(encoding="utf-8")

    assert "--extra browser" in dockerfile
    assert "--extra ocr" not in dockerfile
