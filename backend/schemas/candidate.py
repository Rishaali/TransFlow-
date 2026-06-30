from pydantic import BaseModel, Field
from typing import List, Dict, Optional, Any

# ─── Sub-models ───────────────────────────────────────────────────────────────

class LocationModel(BaseModel):
    city: Optional[str] = None
    region: Optional[str] = None
    country: Optional[str] = None  # ISO-3166 alpha-2 (e.g. "IN", "US")

class LinksModel(BaseModel):
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio: Optional[str] = None
    other: List[str] = Field(default_factory=list)

class SkillItem(BaseModel):
    name: str
    confidence: float  # 0–100
    sources: List[str] = Field(default_factory=list)  # e.g. ["csv", "resume"]

class ExperienceItem(BaseModel):
    company: Optional[str] = None
    title: Optional[str] = None
    start: Optional[str] = None   # YYYY-MM
    end: Optional[str] = None     # YYYY-MM or "Present"
    summary: Optional[str] = None

class EducationItem(BaseModel):
    institution: Optional[str] = None
    degree: Optional[str] = None
    field: Optional[str] = None
    end_year: Optional[int] = None

class ProvenanceItem(BaseModel):
    field: str
    source: str   # e.g. "csv", "resume_pdf", "inferred"
    method: str   # e.g. "regex", "direct_map", "nlp_extract"

class LanguageItem(BaseModel):
    language: str
    proficiency: Optional[str] = None

# ─── Confidence & Explanations (internal, for the audit tab) ──────────────────

class ConfidenceBreakdown(BaseModel):
    score: float
    breakdown: Dict[str, float]

class ExplanationModel(BaseModel):
    field: str
    source: str
    original_value: Optional[str] = None
    normalized_value: Optional[Any] = None
    operations_applied: List[str] = Field(default_factory=list)
    validation_status: str  # "VALID", "INVALID", "MISSING", "INFERRED", "CORRECTED"
    confidence: float
    explanation: str

class ProfileMetadata(BaseModel):
    processing_time_ms: float
    fields_normalized: int
    fields_corrected: int
    fields_missing: int
    fields_inferred: int
    overall_confidence: float
    source_type: str = "csv"   # "csv" | "resume_pdf" | "resume_docx"
    warnings: List[str] = Field(default_factory=list)

# ─── Main Canonical Profile ────────────────────────────────────────────────────

class CandidateProfile(BaseModel):
    candidate_id: str                                      # uuid4
    full_name: Optional[str] = None
    emails: List[str] = Field(default_factory=list)        # string[]
    phones: List[str] = Field(default_factory=list)        # E.164 string[]
    location: LocationModel = Field(default_factory=LocationModel)
    links: LinksModel = Field(default_factory=LinksModel)
    headline: Optional[str] = None                         # string | null
    years_experience: Optional[float] = None               # number | null
    skills: List[SkillItem] = Field(default_factory=list)  # [{name, confidence, sources[]}]
    experience: List[ExperienceItem] = Field(default_factory=list)
    education: List[EducationItem] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    languages: List[LanguageItem] = Field(default_factory=list)
    provenance: List[ProvenanceItem] = Field(default_factory=list)
    overall_confidence: float = 0.0
    confidence: ConfidenceBreakdown = Field(
        default_factory=lambda: ConfidenceBreakdown(score=0.0, breakdown={})
    )
    explanations: Dict[str, ExplanationModel] = Field(default_factory=dict)
    metadata: Optional[ProfileMetadata] = None

# ─── API Response ──────────────────────────────────────────────────────────────

class BatchProcessingResponse(BaseModel):
    status: str
    processing_time_ms: float
    total_records: int
    success_records: int
    failed_records: int
    overall_confidence: float
    statistics: Dict[str, Any]
    candidates: List[CandidateProfile]
    errors: List[Dict[str, Any]] = Field(default_factory=list)
