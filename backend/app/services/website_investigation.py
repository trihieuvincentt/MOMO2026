from dataclasses import asdict, is_dataclass
from datetime import datetime, timedelta, timezone

from backend.app.services.content_extractor import extract_website_content
from backend.app.services.evidence_fusion import EvidenceFusionService
from backend.app.services.fusion_risk_adapter import fusion_to_risk_assessment
from backend.app.services.link_analyzer import analyze_links
from backend.app.services.website_assessment import assess_website


class WebsiteInvestigationService:
    def __init__(self, *, snapshot_service, cache, visual_service=None, reputation_provider=None, graph_repository=None):
        self.snapshot_service = snapshot_service
        self.cache = cache
        self.visual_service = visual_service
        self.reputation_provider = reputation_provider
        self.graph_repository = graph_repository

    def analyze(self, url: str, *, force_reanalysis: bool = False, claimed_brands: list[str] | None = None) -> dict:
        brands = sorted({brand.strip() for brand in (claimed_brands or []) if brand.strip()})
        cached = self.cache.get(url, force_reanalysis=force_reanalysis)
        if cached is not None:
            payload = cached.payload
            cached_brands = payload.get("analysis_context", {}).get("claimed_brands", [])
            if cached_brands == brands:
                return {**payload, "cache_hit": True}

        snapshot = self.snapshot_service.capture(url)
        content = extract_website_content(snapshot.html, base_url=snapshot.final_url)
        links = analyze_links(
            content,
            source_url=snapshot.final_url,
            claimed_brands=claimed_brands or [],
            reputation_provider=self.reputation_provider,
        )
        visual = None
        if self.visual_service is not None:
            visual = self.visual_service.analyze(
                snapshot,
                claimed_brands=brands,
                deterministic_context=self._deterministic_context(content, links),
            )
        fusion = EvidenceFusionService().fuse(
            visual=visual,
            content=content,
            links=links,
            reputation_matches=sum(1 for item in links.links if item.reputation_matched),
        )
        risk_assessment = fusion_to_risk_assessment(fusion)
        website_category = (visual.site_type if visual and visual.status == "success" else "unknown")
        reputation_failed = any("reputation lookup failed" in limitation.lower() for limitation in links.limitations)
        coverage = {
            "reputation": "error" if reputation_failed else ("detected" if any(item.reputation_matched for item in links.links) else "not_detected"),
            "visual_analysis": "completed" if visual and visual.status == "success" else ("error" if visual and visual.status == "degraded" else "not_checked"),
            "form_analysis": "detected" if content.forms else "not_detected",
            "domain_analysis": "detected" if any(item.indicators for item in links.links) else "not_detected",
            "redirect_analysis": "detected" if len(snapshot.redirect_chain) > 1 else "not_detected",
        }
        assessment = assess_website(
            category=website_category,
            category_confidence=1.0 if website_category != "unknown" else 0.0,
            findings=self._assessment_findings(fusion, snapshot.final_url, links),
            coverage=coverage,
        )
        content_payload = self._serialize(content)
        # Keep extracted metadata for reuse, but do not retain full rendered page text.
        content_payload.pop("visible_text", None)
        payload = {
            "snapshot": {
                "normalized_url": snapshot.normalized_url,
                "final_url": snapshot.final_url,
                "status_code": snapshot.status_code,
                "title": snapshot.title,
                "redirect_chain": list(snapshot.redirect_chain),
            },
            "content": content_payload,
            "links": self._serialize(links),
            "visual": self._serialize(visual),
            "fusion": self._serialize(fusion),
            "risk_assessment": self._serialize(risk_assessment),
            "website_category": self._serialize(assessment.website_category),
            "security_assessment": self._serialize(assessment.security_assessment),
            "policy_flags": assessment.policy_flags,
            "investigation_coverage": assessment.investigation_coverage,
            "assessment_findings": self._serialize(assessment.findings),
            "assessment_reason": assessment.reason,
            "analysis_context": {"claimed_brands": brands},
            "cache_hit": False,
        }
        self.cache.put(snapshot.normalized_url, payload)
        if self.graph_repository is not None:
            expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
            self.graph_repository.save_website(
                snapshot.normalized_url,
                {"snapshot": payload["snapshot"], "analysis_context": payload["analysis_context"]},
                expires_at=expires_at,
            )
            for link in payload["links"]["links"]:
                self.graph_repository.save_link(snapshot.normalized_url, link)
            self.graph_repository.save_analysis(
                snapshot.normalized_url,
                {"visual": payload["visual"], "content": payload["content"], "links": payload["links"], "fusion": payload["fusion"]},
            )
        return payload

    @staticmethod
    def _assessment_findings(fusion, affected_url: str, links) -> list[dict]:
        findings = []
        for reason in fusion.reasons:
            category = (
                "malicious_reputation_match" if reason.evidence_source == "reputation_provider"
                else "suspicious_form_behavior" if reason.evidence_source in {"visual_analysis", "content_extraction"}
                else "suspicious_domain"
            )
            findings.append({
                "category": category,
                "severity": reason.severity,
                "confidence": 0.8 if reason.severity == "high" else 0.6,
                "evidence_source": reason.evidence_source,
                "description": reason.description,
                "affected_url": next((item.url for item in links.links if reason.evidence_source == "reputation_provider" and item.reputation_matched), affected_url),
            })
        return findings

    @staticmethod
    def _deterministic_context(content, links) -> str:
        sensitive = [field.name for form in content.forms for field in form.fields if field.sensitivity == "sensitive"]
        return f"Sensitive fields: {', '.join(sensitive) or 'none'}; external targets: {len(links.deep_analysis_targets)}"

    @classmethod
    def _serialize(cls, value):
        if value is None:
            return None
        if hasattr(value, "model_dump"):
            return value.model_dump(mode="json")
        if is_dataclass(value):
            return {key: cls._serialize(item) for key, item in asdict(value).items()}
        if isinstance(value, dict):
            return {key: cls._serialize(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [cls._serialize(item) for item in value]
        if hasattr(value, "__dict__"):
            return {key: cls._serialize(item) for key, item in vars(value).items()}
        return value
