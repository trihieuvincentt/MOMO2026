from pathlib import Path


APP = (Path(__file__).parents[2] / "frontend" / "app.js").read_text(encoding="utf-8")


def test_website_report_renders_category_verdict_coverage_and_findings():
    assert "website_category" in APP
    assert "security_assessment" in APP
    assert "investigation_coverage" in APP
    assert "assessment_findings" in APP
    assert "Recommended actions" in APP
