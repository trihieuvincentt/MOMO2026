from enum import StrEnum

from pydantic import BaseModel, Field


class SecurityVerdict(StrEnum):
    SAFE = "SAFE"
    SUSPICIOUS = "SUSPICIOUS"
    MALICIOUS = "MALICIOUS"
    INCONCLUSIVE = "INCONCLUSIVE"


class RiskLevel(StrEnum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class WebsiteCategory(BaseModel):
    primary: str = "unknown"
    secondary: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    evidence: list[str] = Field(default_factory=list)


class ThreatFinding(BaseModel):
    category: str
    severity: str
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_source: str
    description: str
    affected_url: str
    detection_timestamp: str | None = None


class SecurityAssessment(BaseModel):
    verdict: SecurityVerdict
    risk_score: int = Field(ge=0, le=100)
    risk_level: RiskLevel
    confidence: str
    explanation: str
    unknowns: list[str] = Field(default_factory=list)


class InvestigationResponse(BaseModel):
    website_category: WebsiteCategory
    security_assessment: SecurityAssessment
    policy_flags: list[str] = Field(default_factory=list)
    investigation_coverage: dict[str, str] = Field(default_factory=dict)
    findings: list[ThreatFinding] = Field(default_factory=list)
    reason: str
