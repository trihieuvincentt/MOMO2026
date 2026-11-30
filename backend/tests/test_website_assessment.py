from backend.app.schemas.website_assessment import SecurityVerdict, RiskLevel
from backend.app.services.website_assessment import assess_website


def test_gambling_category_does_not_create_malicious_verdict():
    result = assess_website(
        category="gambling",
        category_confidence=0.95,
        category_evidence=["betting language"],
        findings=[],
        coverage={
            "reputation": "not_detected",
            "visual_analysis": "not_detected",
            "form_analysis": "not_detected",
            "domain_analysis": "not_detected",
            "redirect_analysis": "not_detected",
        },
    )

    assert result.website_category.primary == "gambling"
    assert result.security_assessment.verdict == SecurityVerdict.SAFE
    assert result.security_assessment.risk_score == 0
    assert result.security_assessment.risk_level == RiskLevel.LOW
    assert "gambling" in result.policy_flags


def test_reputation_error_is_inconclusive_not_clean():
    result = assess_website(
        category="banking",
        findings=[],
        coverage={"reputation": "error", "visual_analysis": "not_checked"},
    )

    assert result.security_assessment.verdict == SecurityVerdict.INCONCLUSIVE
    assert result.security_assessment.risk_score == 0
    assert "reputation" in result.investigation_coverage
    assert any("error" in item.lower() for item in result.security_assessment.unknowns)


def test_confirmed_malicious_finding_overrides_low_numeric_score():
    result = assess_website(
        category="technology",
        findings=[{
            "category": "malware_distribution",
            "severity": "high",
            "confidence": 0.99,
            "evidence_source": "reputation_provider",
            "description": "Known malware distribution record",
            "affected_url": "https://example.com/",
        }],
        coverage={"reputation": "detected", "domain_analysis": "not_detected"},
    )

    assert result.security_assessment.verdict == SecurityVerdict.MALICIOUS
    assert result.security_assessment.risk_score >= 80
    assert result.security_assessment.risk_level == RiskLevel.CRITICAL


def test_suspicious_and_incomplete_evidence_is_suspicious_with_explanation():
    result = assess_website(
        category="banking",
        findings=[{
            "category": "credential_harvesting",
            "severity": "high",
            "confidence": 0.8,
            "evidence_source": "form_analysis",
            "description": "Password and OTP requested",
            "affected_url": "https://example.com/login",
        }],
        coverage={"form_analysis": "detected", "reputation": "not_checked"},
    )

    assert result.security_assessment.verdict == SecurityVerdict.SUSPICIOUS
    assert result.security_assessment.risk_score >= 50
    assert result.security_assessment.confidence in {"medium", "high"}
    assert result.reason
