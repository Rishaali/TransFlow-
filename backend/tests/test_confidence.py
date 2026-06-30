import pytest
from backend.services.confidence import calculate_profile_confidence


def test_confidence_calculations():
    """
    Tests the hybrid multi-algorithm confidence engine.
    Scores are validated by range since the hybrid (Regex + Jaccard + RapidFuzz
    + Rule-Based) engine produces nuanced non-integer results.
    """
    # Fully clean profile
    profile = {
        "full_name": "John Doe",
        "email": "john@gmail.com",
        "phone": "+919876543210",
        "location": "San Francisco",
        "urls": ["https://linkedin.com/in/johndoe"],
        "skills": ["FastAPI", "Python"],
        "education": [{"degree": "Bachelor of Science", "institution": "Stanford"}],
        "experience": [{"job_title": "Software Engineer", "company": "Google"}],
        "languages": [],
        "certifications": []
    }

    operations = {
        "full_name": ["Trimmed whitespace"],
        "email": ["Converted email address to lowercase"],
        "phone": ["Inferred +91 (India) country code for 10-digit mobile number",
                  "Removed non-numeric characters"],
        "location": ["Trimmed whitespace"],
        "urls": [],
        "skills": ["Sorted skills alphabetically"],
        "education": ["Parsed unstructured education string into structured fields"],
        "experience": ["Parsed unstructured experience string into structured fields"],
        "certifications": [],
        "languages": []
    }

    overall, breakdown, exps = calculate_profile_confidence(profile, operations, [])

    # ── Email: passes regex + gmail domain fuzzy match → high score (85–100)
    assert 85.0 <= breakdown["email"] <= 100.0, f"email score {breakdown['email']} out of range"

    # ── Phone: E.164 prefix present, but country code was inferred → deducted (65–88)
    assert 65.0 <= breakdown["phone"] <= 88.0, f"phone score {breakdown['phone']} out of range"

    # ── Skills: Jaccard + RapidFuzz against canonical list (FastAPI, Python are canonical) → high (75–100)
    assert 75.0 <= breakdown["skills"] <= 100.0, f"skills score {breakdown['skills']} out of range"

    # ── Education: structured list with 1 item → moderate/high (60–95)
    assert 60.0 <= breakdown["education"] <= 95.0, f"education score {breakdown['education']} out of range"

    # ── Experience: structured list with 1 item → moderate/high (60–95)
    assert 60.0 <= breakdown["experience"] <= 95.0, f"experience score {breakdown['experience']} out of range"

    # ── Overall: weighted average with most fields present → should be decent (70–97)
    assert 70.0 <= overall <= 97.0, f"overall score {overall} out of range"

    # ── Explanations should be present for all weighted fields
    weighted_fields = ["full_name", "email", "phone", "location", "skills", "education", "experience", "urls"]
    for field in weighted_fields:
        assert field in exps, f"Missing explanation for '{field}'"
        assert len(exps[field]) > 10, f"Explanation for '{field}' too short"


def test_missing_field_scores_zero():
    """Fields that are None or empty list must score exactly 0."""
    profile = {
        "full_name": None,
        "email": None,
        "phone": None,
        "location": None,
        "urls": [],
        "skills": [],
        "education": [],
        "experience": [],
    }
    operations = {f: [] for f in profile}
    overall, breakdown, exps = calculate_profile_confidence(profile, operations, [])

    for field in ["full_name", "email", "phone", "skills", "education", "experience"]:
        assert breakdown[field] == 0.0, f"Expected 0 for missing '{field}', got {breakdown[field]}"

    assert overall == 0.0, f"Expected overall 0 for empty profile, got {overall}"


def test_inferred_phone_deducted():
    """Inferred phone country code should result in a lower score than a direct one."""
    profile_inferred = {"phone": "+919876543210", **{f: None for f in
                        ["full_name","email","location","urls","skills","education","experience"]}}
    profile_direct   = {"phone": "+919876543210", **{f: None for f in
                        ["full_name","email","location","urls","skills","education","experience"]}}

    ops_inferred = {"phone": ["Inferred +91 (India) country code for 10-digit mobile number"]}
    ops_direct   = {"phone": ["Formatted with leading plus sign (+1)"]}
    extra_ops    = {f: [] for f in ["full_name","email","location","urls","skills","education","experience"]}

    _, bd_inf, _ = calculate_profile_confidence(profile_inferred, {**ops_inferred, **extra_ops}, [])
    _, bd_dir, _ = calculate_profile_confidence(profile_direct,   {**ops_direct,   **extra_ops}, [])

    assert bd_inf["phone"] < bd_dir["phone"], (
        f"Inferred phone ({bd_inf['phone']}) should score less than direct ({bd_dir['phone']})"
    )
