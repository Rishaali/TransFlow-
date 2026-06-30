import json
import pytest
from backend.services.exporter import export_profile_to_json_str
from backend.schemas.candidate import CandidateProfile, ConfidenceBreakdown, ProfileMetadata

def test_export_profile_to_json_str():
    # Construct a simple Pydantic profile
    profile = CandidateProfile(
        candidate_id="test-uuid-1234",
        full_name="John Doe",
        emails=["john@example.com"],
        phones=["+919876543210"],
        location={"city": "New York", "region": "NY", "country": "US"},
        links={"linkedin": "https://linkedin.com", "other": []},
        skills=[{"name": "Python", "confidence": 100.0, "sources": ["csv"]}],
        education=[],
        experience=[],
        languages=[],
        certifications=[],
        confidence=ConfidenceBreakdown(score=100.0, breakdown={"full_name": 100.0}),
        explanations={},
        metadata=ProfileMetadata(
            processing_time_ms=5.0,
            fields_normalized=1,
            fields_corrected=0,
            fields_missing=0,
            fields_inferred=0,
            overall_confidence=100.0,
            warnings=[]
        )
    )
    
    json_str = export_profile_to_json_str(profile)
    
    # Assert JSON structure
    loaded = json.loads(json_str)
    assert loaded["full_name"] == "John Doe"
    assert loaded["emails"] == ["john@example.com"]
    assert loaded["confidence"]["score"] == 100.0
    
    # Check pretty printed (has newlines and indents)
    assert "\n" in json_str
    assert "  " in json_str

