from backend.app.services.browser_snapshot import BrowserSnapshot
from backend.app.services.website_investigation import WebsiteInvestigationService


class Snapshot:
    def capture(self, url):
        return BrowserSnapshot(
            requested_url=url,
            normalized_url="https://example.com/",
            final_url="https://example.com/",
            status_code=200,
            title="Example",
            screenshot_bytes=b"PNG",
            html='<html><title>Example</title><h1>Betting</h1></html>',
            redirect_chain=("https://example.com/",),
        )


class Cache:
    def get(self, url, *, force_reanalysis=False):
        return None

    def put(self, url, payload):
        return payload


class GamblingVisual:
    def analyze(self, snapshot, *, claimed_brands, deterministic_context):
        return type("Visual", (), {
            "status": "success", "site_type": "gambling", "detected_brands": [],
            "forms": [], "indicators": [], "sensitive_data_requested": [],
            "limitations": [], "screenshot_url": None, "model_name": "test",
        })()


def test_website_payload_contains_independent_category_verdict_and_coverage():
    result = WebsiteInvestigationService(
        snapshot_service=Snapshot(),
        cache=Cache(),
        visual_service=GamblingVisual(),
    ).analyze("https://example.com")

    assert result["website_category"]["primary"] == "gambling"
    assert result["security_assessment"]["verdict"] == "SAFE"
    assert result["policy_flags"] == ["gambling"]
    assert result["investigation_coverage"]["visual_analysis"] == "completed"
    assert result["security_assessment"]["risk_score"] == 0
