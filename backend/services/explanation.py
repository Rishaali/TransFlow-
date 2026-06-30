import logging
from typing import Dict, Any, List
from backend.schemas.candidate import ExplanationModel
from backend.services.cleaner import is_null_like

logger = logging.getLogger("app.services.explanation")

# Maps standard field name to its common alias keys in the original CSV row
FIELD_TO_CSV_ALIASES = {
    "full_name": ["name", "full_name", "fullname", "candidate_name", "candidate name", "candidate", "first_name", "last_name", "firstname", "lastname"],
    "email": ["email", "email_id", "email_address", "mail", "email address", "emailid"],
    "phone": ["phone", "phone_number", "phonenumber", "mobile", "contact", "contact_number", "telephone", "phone_no"],
    "location": ["location", "city", "address", "country", "state", "loc"],
    "urls": ["urls", "url", "links", "link", "linkedin", "linkedin_url", "github", "github_url", "portfolio", "website"],
    "skills": ["skills", "skill", "tech", "technology", "technologies", "key_skills", "key skills", "languages_known_tech", "skills/technologies"],
    "education": ["education", "degree", "school", "university", "college", "graduation", "grad_year", "graduation_year", "study"],
    "experience": ["experience", "company", "job_title", "job title", "title", "work_history", "history", "employer"],
    "languages": ["languages", "language", "lang", "spoken_languages"],
    "certifications": ["certifications", "certification", "certs", "cert", "credentials"]
}

def extract_original_value(field: str, original_row: Dict[str, Any]) -> str:
    """Helper to extract and format the raw value from the original CSV row."""
    aliases = FIELD_TO_CSV_ALIASES.get(field, [field])
    
    # Check if there is an exact key in the row matching any alias
    found_vals = []
    for key, val in original_row.items():
        key_lower = key.lower().strip().replace("_", " ").replace("-", " ").replace(".", "")
        if key_lower in aliases or any(a in key_lower for a in aliases):
            if val is not None and str(val).strip() != "":
                found_vals.append(f"{key}: {val}")
                
    if not found_vals:
        return "Not present in CSV"
        
    return " | ".join(found_vals)

def generate_explanations(
    original_row: Dict[str, Any],
    cleaned_profile: Dict[str, Any],
    operations: Dict[str, List[str]],
    confidence_breakdown: Dict[str, float],
    confidence_explanations: Dict[str, str],
    validation_warnings: List[str]
) -> Dict[str, ExplanationModel]:
    """
    Generates explanation objects for every output field.
    """
    explanations = {}
    
    for field in confidence_breakdown.keys():
        orig_val = extract_original_value(field, original_row)
        norm_val = cleaned_profile.get(field)
        ops = operations.get(field, [])
        score = confidence_breakdown.get(field, 0.0)
        exp_text = confidence_explanations.get(field, "")
        
        # Calculate Validation Status
        status = "VALID"
        if norm_val is None or (isinstance(norm_val, list) and len(norm_val) == 0):
            status = "MISSING"
        else:
            # Check if there is a warning related to this field
            has_warning = False
            for warn in validation_warnings:
                if field in warn.lower() or (field == "full_name" and "name" in warn.lower()):
                    has_warning = True
                    break
            if has_warning:
                status = "INVALID"
            elif any("inferred" in o.lower() for o in ops):
                status = "INFERRED"
            elif any("standardized" in o.lower() or "removed" in o.lower() or "parsed" in o.lower() for o in ops):
                status = "CORRECTED"
                
        explanations[field] = ExplanationModel(
            field=field,
            source="Recruiter CSV",
            original_value=orig_val,
            normalized_value=norm_val,
            operations_applied=ops,
            validation_status=status,
            confidence=score,
            explanation=exp_text
        )
        
    return explanations
