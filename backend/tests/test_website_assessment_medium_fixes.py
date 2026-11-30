from backend.app.services.website_assessment import assess_website


def test_unknown_category_has_zero_confidence():
    result = assess_website(category="unsupported_ai_label", category_confidence=1.0)
    assert result.website_category.primary == "unknown"
    assert result.website_category.confidence == 0.0


def test_duplicate_underlying_findings_are_scored_once():
    finding = {
        "category": "credential_harvesting", "severity": "high", "confidence": 0.9,
        "evidence_source": "visual_analysis", "description": "Password requested",
        "affected_url": "https://example.com/login",
    }
    result = assess_website(category="banking", findings=[finding, {**finding, "evidence_source": "content_extraction"}])
    assert result.security_assessment.risk_score == 63


def test_reputation_finding_keeps_malicious_category_and_target():
    from types import SimpleNamespace
    from backend.app.services.website_investigation import WebsiteInvestigationService
    from backend.app.services.browser_snapshot import BrowserSnapshot

    class Snapshot:
        def capture(self, url):
            return BrowserSnapshot(url, "https://example.com/", "https://example.com/", 200, "Example", b"PNG", "<html></html>", (url,))
    class Cache:
        def get(self, url, *, force_reanalysis=False): return None
        def put(self, url, payload): return payload
    class Links:
        limitations = []
        deep_analysis_targets = []
        links = [SimpleNamespace(reputation_matched=True, indicators=("reputation_match",), severity="high", role="login", relationship="external", domain="evil.example", url="https://evil.example/login")]
    import backend.app.services.website_investigation as module
    original = module.analyze_links
    module.analyze_links = lambda *args, **kwargs: Links()
    try:
        result = WebsiteInvestigationService(snapshot_service=Snapshot(), cache=Cache()).analyze("https://example.com")
    finally:
        module.analyze_links = original
    assert any(item["affected_url"] == "https://evil.example/login" for item in result["assessment_findings"])
