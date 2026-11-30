from backend.app.services.browser_snapshot import BrowserSnapshot
from backend.app.services.website_investigation import WebsiteInvestigationService


class Snapshot:
    def capture(self, url):
        return BrowserSnapshot(
            requested_url=url, normalized_url="https://example.com/", final_url="https://example.com/",
            status_code=200, title="Example", screenshot_bytes=b"PNG",
            html='<html><title>Example</title></html>', redirect_chain=("https://example.com/",),
        )


class Cache:
    def get(self, url, *, force_reanalysis=False): return None
    def put(self, url, payload): return payload


class Links:
    def __init__(self, links, limitations=()): self.links = links; self.limitations = list(limitations); self.deep_analysis_targets = []


def test_reputation_match_becomes_malicious_finding(monkeypatch):
    from backend.app.services import website_investigation as module
    monkeypatch.setattr(module, "analyze_links", lambda *args, **kwargs: Links([
        type("Link", (), {"reputation_matched": True, "indicators": ("reputation_match",), "severity": "high", "role": "login", "relationship": "external", "domain": "evil.example", "url": "https://evil.example/login"})()
    ]))
    result = WebsiteInvestigationService(snapshot_service=Snapshot(), cache=Cache()).analyze("https://example.com")
    assert result["security_assessment"]["verdict"] == "MALICIOUS"
    assert any(item["category"] == "malicious_reputation_match" for item in result["assessment_findings"])


def test_reputation_lookup_failure_is_inconclusive(monkeypatch):
    from backend.app.services import website_investigation as module
    monkeypatch.setattr(module, "analyze_links", lambda *args, **kwargs: Links([], ["Reputation lookup failed for example.com."]))
    result = WebsiteInvestigationService(snapshot_service=Snapshot(), cache=Cache()).analyze("https://example.com")
    assert result["security_assessment"]["verdict"] == "INCONCLUSIVE"
    assert result["investigation_coverage"]["reputation"] == "error"
