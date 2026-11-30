from collections.abc import Mapping, Sequence

from backend.app.schemas.website_assessment import (
    InvestigationResponse,
    RiskLevel,
    SecurityAssessment,
    SecurityVerdict,
    ThreatFinding,
    WebsiteCategory,
)

_CATEGORIES = {
    "education", "banking", "finance", "ecommerce", "gambling", "social_media",
    "entertainment", "healthcare", "government", "technology", "cryptocurrency",
    "adult_content", "unknown",
}
_POLICY_FLAGS = {"gambling", "adult_content", "high_risk_financial_services", "cryptocurrency"}
_MALICIOUS = {"phishing", "malware_distribution", "malicious_reputation_match"}
_SUSPICIOUS = {
    "brand_impersonation", "suspicious_redirect", "credential_harvesting",
    "suspicious_domain", "suspicious_form_behavior",
}


def _risk_level(score: int) -> RiskLevel:
    if score >= 80:
        return RiskLevel.CRITICAL
    if score >= 50:
        return RiskLevel.HIGH
    if score >= 20:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def _score(finding: ThreatFinding) -> int:
    weights = {"critical": 100, "high": 70, "medium": 40, "low": 15}
    return round(weights.get(finding.severity.lower(), 15) * finding.confidence)


def assess_website(
    *,
    category: str = "unknown",
    category_confidence: float = 0.0,
    category_evidence: Sequence[str] = (),
    findings: Sequence[ThreatFinding | Mapping[str, object]] = (),
    coverage: Mapping[str, str] | None = None,
) -> InvestigationResponse:
    normalized_category = category.strip().lower().replace(" ", "_") or "unknown"
    if normalized_category not in _CATEGORIES:
        normalized_category = "unknown"
        category_confidence = 0.0
    parsed_findings = [item if isinstance(item, ThreatFinding) else ThreatFinding.model_validate(item) for item in findings]
    deduplicated: list[ThreatFinding] = []
    seen_findings: set[tuple[str, str, str]] = set()
    for finding in parsed_findings:
        key = (finding.category, finding.description, finding.affected_url)
        if key not in seen_findings:
            seen_findings.add(key)
            deduplicated.append(finding)
    parsed_findings = deduplicated
    coverage_map = dict(coverage or {})
    unknowns = [
        f"{module} check returned {status}."
        for module, status in coverage_map.items()
        if status in {"error", "not_checked", "partial"}
    ]
    malicious = [item for item in parsed_findings if item.category in _MALICIOUS and item.confidence >= 0.8]
    suspicious = [item for item in parsed_findings if item.category in _SUSPICIOUS]
    score = min(100, sum(_score(item) for item in parsed_findings))
    errors_or_missing = any(status in {"error", "not_checked", "partial"} for status in coverage_map.values())
    if malicious:
        verdict = SecurityVerdict.MALICIOUS
        explanation = "Confirmed malicious evidence was detected."
        confidence = "high"
    elif suspicious:
        verdict = SecurityVerdict.SUSPICIOUS
        explanation = "Meaningful suspicious indicators were detected."
        confidence = "high" if any(item.confidence >= 0.8 for item in suspicious) else "medium"
    elif errors_or_missing:
        verdict = SecurityVerdict.INCONCLUSIVE
        explanation = "Investigation coverage is insufficient to determine website safety."
        confidence = "low"
    else:
        verdict = SecurityVerdict.SAFE
        explanation = "Completed checks found no confirmed malicious or suspicious indicators."
        confidence = "medium"
    if malicious:
        score = max(score, 80)
    return InvestigationResponse(
        website_category=WebsiteCategory(
            primary=normalized_category,
            confidence=category_confidence,
            evidence=list(category_evidence),
        ),
        security_assessment=SecurityAssessment(
            verdict=verdict,
            risk_score=score,
            risk_level=_risk_level(score),
            confidence=confidence,
            explanation=explanation,
            unknowns=unknowns,
        ),
        policy_flags=[normalized_category] if normalized_category in _POLICY_FLAGS else [],
        investigation_coverage=coverage_map,
        findings=parsed_findings,
        reason=explanation,
    )
