"""
confidence.py — Hybrid Multi-Algorithm Confidence Scoring Engine

Algorithms used:
  • Regex Validation      — binary format check per field type
  • Rule-Based Priority   — domain rules (phone country code, date format, etc.)
  • Jaccard Similarity    — token-overlap quality for list/text fields
  • RapidFuzz             — fuzzy string similarity for name/skill canonicalization
  • Weighted Heuristic    — per-field importance weights
  • Weighted Sum          — final aggregation across all fields
"""
import re
import logging
from typing import Any, Dict, List, Tuple

logger = logging.getLogger("app.services.confidence")

# ---------------------------------------------------------------------------
# Field weights — must sum to 1.0
# ---------------------------------------------------------------------------
FIELD_WEIGHTS: Dict[str, float] = {
    "full_name":  0.20,
    "email":      0.18,
    "phone":      0.15,
    "location":   0.10,
    "skills":     0.12,
    "experience": 0.12,
    "education":  0.08,
    "urls":       0.05,
}

# ---------------------------------------------------------------------------
# Canonical skill list for Jaccard / RapidFuzz matching
# ---------------------------------------------------------------------------
CANONICAL_SKILLS: List[str] = [
    "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "Go", "Rust",
    "React", "Vue", "Angular", "Node.js", "FastAPI", "Django", "Flask",
    "SQL", "PostgreSQL", "MySQL", "MongoDB", "Redis", "Elasticsearch",
    "AWS", "Azure", "GCP", "Docker", "Kubernetes", "Terraform", "CI/CD",
    "Machine Learning", "Deep Learning", "TensorFlow", "PyTorch", "Pandas",
    "Data Analysis", "Computer Vision", "NLP", "REST API", "GraphQL",
    "Git", "Linux", "Agile", "Scrum", "Figma", "Excel", "Power BI",
]

# ---------------------------------------------------------------------------
# Regex patterns for format validation
# ---------------------------------------------------------------------------
_EMAIL_RE    = re.compile(r"^[a-zA-Z0-9_.+\-]+@[a-zA-Z0-9\-]+\.[a-zA-Z]{2,}$")
_PHONE_RE    = re.compile(r"^\+\d{7,15}$")
_URL_RE      = re.compile(r"^https?://[^\s]{3,}$")
_DATE_RE     = re.compile(r"^\d{4}(-\d{2})?$")          # YYYY or YYYY-MM
_NAME_RE     = re.compile(r"^[A-Za-zÀ-ÿ\s'\-\.]{2,60}$")
_LOCATION_RE = re.compile(r"^[A-Za-zÀ-ÿ\s,\.\-]{2,120}$")


# ===========================================================================
# Algorithm 1: Regex Validation  (0 or 25 pts)
# ===========================================================================
def _regex_score(field: str, value: Any) -> Tuple[float, str]:
    """Binary format check using regular expressions."""
    patterns = {
        "email":    (_EMAIL_RE,    "E-mail format (RFC-5322)"),
        "phone":    (_PHONE_RE,    "E.164 international phone format"),
        "urls":     (_URL_RE,      "URL scheme (http/https)"),
        "full_name":(_NAME_RE,     "Name pattern (letters, spaces, hyphens)"),
        "location": (_LOCATION_RE, "Location pattern"),
    }
    if field not in patterns:
        return 25.0, "No format constraint — accepted as-is."

    pattern, desc = patterns[field]
    check_val = value if isinstance(value, str) else (value[0] if isinstance(value, list) and value else "")

    if not check_val:
        return 0.0, "Empty value — regex check skipped."
    if pattern.match(str(check_val).strip()):
        return 25.0, f"Passed {desc} validation."
    return 10.0, f"Partial/failed {desc} validation."


# ===========================================================================
# Algorithm 2: Jaccard Similarity  (0–25 pts)
# Measures token overlap between a text value and a reference vocabulary
# ===========================================================================
def _jaccard_score(field: str, value: Any) -> Tuple[float, str]:
    """Jaccard similarity — token overlap against a relevant reference set."""
    if value is None or (isinstance(value, list) and not value):
        return 0.0, "Empty — Jaccard skipped."

    # For skills: compare extracted skill names against canonical list
    if field == "skills":
        if not isinstance(value, list):
            return 10.0, "Skills not a list."
        extracted = {s.lower() if isinstance(s, str) else s.get("name","").lower() for s in value}
        canonical = {s.lower() for s in CANONICAL_SKILLS}
        if not extracted:
            return 0.0, "No skills extracted."
        intersection = extracted & canonical
        union = extracted | canonical
        jaccard = len(intersection) / len(union) if union else 0.0
        # Scale: >20% overlap → full 25 pts, linearly
        pts = min(25.0, jaccard * 125.0)
        return round(pts, 1), f"Jaccard skill overlap: {len(intersection)}/{len(extracted)} canonical matches ({jaccard:.1%})."

    # For experience/education: reward non-empty structured lists
    if field in ("experience", "education"):
        count = len(value) if isinstance(value, list) else 0
        pts = min(25.0, count * 8.0)          # 3+ items → full score
        return round(pts, 1), f"Jaccard structure: {count} item(s) present."

    # For location: reward multi-part values (city, country)
    if field == "location":
        parts = len([p for p in str(value).split(",") if p.strip()])
        pts = min(25.0, parts * 12.5)
        return round(pts, 1), f"Location has {parts} component(s)."

    # Fallback: presence check
    return 20.0, "Value present — Jaccard not applicable for this field."


# ===========================================================================
# Algorithm 3: RapidFuzz Fuzzy Matching  (0–25 pts)
# Measures string similarity using token_sort_ratio
# ===========================================================================
def _rapidfuzz_score(field: str, value: Any) -> Tuple[float, str]:
    """RapidFuzz token_sort_ratio quality scoring."""
    try:
        from rapidfuzz import fuzz, process
    except ImportError:
        return 20.0, "RapidFuzz not installed — default score."

    if value is None or (isinstance(value, list) and not value):
        return 0.0, "Empty — RapidFuzz skipped."

    # Skill canonicalization: best fuzzy match in CANONICAL_SKILLS
    if field == "skills":
        if not isinstance(value, list):
            return 10.0, "Skills not a list."
        names = [s if isinstance(s, str) else s.get("name", "") for s in value if s]
        if not names:
            return 0.0, "No skill names."
        matches = []
        for name in names[:15]:                    # cap at 15 for performance
            result = process.extractOne(name, CANONICAL_SKILLS, scorer=fuzz.token_sort_ratio)
            matches.append(result[1] if result else 0)
        avg = sum(matches) / len(matches) if matches else 0
        pts = round(avg / 4.0, 1)                  # 100% match → 25 pts
        return min(25.0, pts), f"RapidFuzz avg skill similarity: {avg:.1f}%."

    # Full name: check for likely person name structure
    if field == "full_name":
        name = str(value).strip()
        words = name.split()
        if len(words) >= 2:
            # Both words should look like proper nouns (capitalized)
            proper = all(w[0].isupper() for w in words if w)
            return (22.0, "Proper-cased full name detected.") if proper else (15.0, "Name casing is inconsistent.")
        return 10.0, "Single-word name — likely incomplete."

    # Email: fuzzy domain check (common providers get higher score)
    if field == "email":
        email_str = str(value)
        common_domains = ["gmail.com", "yahoo.com", "hotmail.com", "outlook.com",
                          "icloud.com", "protonmail.com"]
        domain = email_str.split("@")[-1].lower() if "@" in email_str else ""
        best = process.extractOne(domain, common_domains, scorer=fuzz.ratio)
        ratio = best[1] if best else 0
        pts = 15.0 + (ratio / 10.0)               # 15–25 range
        return round(min(25.0, pts), 1), f"Email domain fuzzy match: {ratio:.0f}%."

    return 20.0, "RapidFuzz — value present, field not specifically scored."


# ===========================================================================
# Algorithm 4: Rule-Based Priority  (0–25 pts)
# Domain-specific business rules with explicit deductions
# ===========================================================================
def _rule_based_score(
    field: str,
    value: Any,
    operations: List[str],
    warnings: List[str],
) -> Tuple[float, str]:
    """Rule-based priority scoring using operations and warnings."""
    score = 25.0
    notes: List[str] = []

    ops_lower = [o.lower() for o in operations]

    # --- Deduction rules ---
    inferred  = any("inferred" in o or "merged" in o for o in ops_lower)
    corrected = any("standardized" in o or "removed corporate" in o
                    or "parsed" in o or "normalized capitalization" in o
                    for o in ops_lower)
    cleaned   = any("spaces" in o or "whitespace" in o or "duplicate" in o
                    or "capitalized" in o or "sorted" in o
                    for o in ops_lower)
    has_warning = any(
        field in w.lower() or (field == "full_name" and "name" in w.lower())
        for w in warnings
    )

    if has_warning:
        score -= 10.0
        notes.append("Field raised validation warning.")
    if inferred:
        deduct = 12.0 if field == "phone" else 8.0
        score -= deduct
        notes.append(f"Value was inferred (−{deduct:.0f} pts).")
    elif corrected:
        score -= 4.0
        notes.append("Value was auto-corrected via business rules (−4 pts).")
    elif cleaned:
        score -= 1.0
        notes.append("Minor whitespace/format cleanup applied (−1 pt).")
    else:
        notes.append("No corrections required — clean original value.")

    # --- Bonus rules ---
    if field == "phone" and value and str(value).startswith("+"):
        score = min(25.0, score + 2.0)
        notes.append("E.164 prefix present (+2 pts).")
    if field == "email" and value and re.search(r"\.[a-z]{2,}$", str(value)):
        score = min(25.0, score + 2.0)
        notes.append("Valid TLD detected (+2 pts).")

    score = max(0.0, min(25.0, score))
    return round(score, 1), " ".join(notes)


# ===========================================================================
# Orchestrator — combine all 4 algorithms
# ===========================================================================
def calculate_field_confidence(
    field_name: str,
    value: Any,
    operations: List[str],
    validation_status: str,
    warnings: List[str],
) -> Tuple[float, str]:
    """
    Hybrid 4-component scorer:
      Component 1 — Existence          (0 or 25 pts)
      Component 2 — Regex Validation   (0–25 pts)
      Component 3 — Jaccard Similarity (0–25 pts)  [quality of content]
      Component 4 — Rule-Based Priority(0–25 pts)  [operations + domain rules]
    Total: 0–100
    """
    # Component 1: Existence
    is_empty = (value is None) or (isinstance(value, list) and len(value) == 0) \
               or (isinstance(value, str) and not value.strip())
    if is_empty:
        return 0.0, "Field is missing — scored 0 across all components."

    existence_pts = 25.0

    # Component 2: Regex
    regex_pts, regex_note = _regex_score(field_name, value)

    # Component 3: Jaccard
    jaccard_pts, jaccard_note = _jaccard_score(field_name, value)

    # Component 4: Rule-Based (RapidFuzz embedded inside for skill fields)
    if field_name in ("skills", "full_name", "email"):
        fuzz_pts, fuzz_note = _rapidfuzz_score(field_name, value)
        rule_pts, rule_note = _rule_based_score(field_name, value, operations, warnings)
        # Blend RapidFuzz + Rule-Based for these fields (50/50 of component 4)
        component4 = round((fuzz_pts + rule_pts) / 2.0, 1)
        comp4_note = f"RapidFuzz: {fuzz_note} Rules: {rule_note}"
    else:
        rule_pts, rule_note = _rule_based_score(field_name, value, operations, warnings)
        component4 = rule_pts
        comp4_note = rule_note

    total = existence_pts + regex_pts + jaccard_pts + component4
    total = max(0.0, min(100.0, total))

    explanation = (
        f"[Exist: {existence_pts:.0f}] "
        f"[Regex: {regex_pts:.0f} — {regex_note}] "
        f"[Jaccard: {jaccard_pts:.0f} — {jaccard_note}] "
        f"[Rules: {component4:.0f} — {comp4_note}] "
        f"→ Total: {total:.1f}/100"
    )
    return round(total, 2), explanation


# ===========================================================================
# Profile-level aggregation
# ===========================================================================
def calculate_profile_confidence(
    cleaned_profile: Dict[str, Any],
    operations: Dict[str, List[str]],
    warnings: List[str],
) -> Tuple[float, Dict[str, float], Dict[str, str]]:
    """
    Computes confidence for all fields and returns:
        overall_score  — weighted sum across FIELD_WEIGHTS
        breakdown      — field → score
        explanations   — field → explanation text
    """
    breakdown: Dict[str, float] = {}
    explanations: Dict[str, str] = {}

    for field in FIELD_WEIGHTS:
        val  = cleaned_profile.get(field)
        ops  = operations.get(field, [])

        # Determine validation status
        if val is None or (isinstance(val, list) and not val):
            status = "MISSING"
        elif any("inferred" in o.lower() or "merged" in o.lower() for o in ops):
            status = "INFERRED"
        elif any("standardized" in o.lower() or "removed" in o.lower()
                 or "parsed" in o.lower() for o in ops):
            status = "CORRECTED"
        else:
            status = "VALID"

        score, expl = calculate_field_confidence(field, val, ops, status, warnings)
        breakdown[field]    = score
        explanations[field] = expl

    # Also score certifications and languages (bonus fields, not in weights)
    for bonus_field in ("certifications", "languages"):
        val = cleaned_profile.get(bonus_field)
        ops = operations.get(bonus_field, [])
        score, expl = calculate_field_confidence(bonus_field, val, ops, "VALID", warnings)
        breakdown[bonus_field]    = score
        explanations[bonus_field] = expl

    # Weighted sum  (only FIELD_WEIGHTS keys contribute to overall)
    weighted_sum  = sum(breakdown[f] * w for f, w in FIELD_WEIGHTS.items())
    total_weight  = sum(FIELD_WEIGHTS.values())
    overall_score = round(weighted_sum / total_weight, 2) if total_weight > 0 else 0.0

    return overall_score, breakdown, explanations
