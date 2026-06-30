"""
projector.py
------------
Projection layer: takes a canonical CandidateProfile and an OutputConfig
and returns a projected dict that conforms to the requested output schema.

Clean separation principle:
  - Internal canonical record (CandidateProfile) is NEVER mutated.
  - The projector only reads from the dict representation.
  - All reshaping, renaming, normalization and validation happens HERE.
"""
import re
import logging
from typing import Any, Dict, List, Optional, Tuple

from backend.schemas.output_config import OutputConfig, FieldConfig

logger = logging.getLogger("app.services.projector")

# ─── Canonical skill list for "canonical" normalization ────────────────────────
CANONICAL_SKILLS = {
    "python", "java", "javascript", "typescript", "c++", "c#", "go", "rust",
    "swift", "kotlin", "php", "ruby", "scala", "r", "sql",
    "react", "angular", "vue", "next.js", "node.js", "django", "flask",
    "fastapi", "spring", "express", "laravel", "rails",
    "aws", "azure", "gcp", "docker", "kubernetes", "terraform", "ansible",
    "jenkins", "ci/cd",
    "pandas", "numpy", "tensorflow", "pytorch", "scikit-learn", "spark",
    "kafka", "airflow", "tableau", "power bi",
    "postgresql", "mysql", "mongodb", "redis", "elasticsearch", "dynamodb",
    "git", "linux", "rest api", "graphql", "microservices", "agile", "scrum",
}

CANONICAL_SKILL_MAP: Dict[str, str] = {s.lower(): s for s in CANONICAL_SKILLS}


# ─── Path Resolution ────────────────────────────────────────────────────────────

_ARRAY_SEGMENT_RE = re.compile(r'^(\w+)\[(\d+|\*)\]$')


def _resolve_path(obj: Any, path: str) -> Any:
    """
    Resolve a JSONPath-like accessor string against a dict/list tree.

    Supported syntax:
      "full_name"          → obj["full_name"]
      "emails[0]"          → obj["emails"][0]
      "phones[0]"          → obj["phones"][0]
      "location.city"      → obj["location"]["city"]
      "skills[*]"          → obj["skills"]           (full list)
      "skills[*].name"     → [s["name"] for s in obj["skills"]]
      "confidence.score"   → obj["confidence"]["score"]
    """
    if obj is None or not path:
        return None

    # Split on the FIRST dot to get the head and the rest
    if "." in path:
        head, rest = path.split(".", 1)
    else:
        head, rest = path, None

    # ── Array segment: key[N] or key[*] ──
    arr_match = _ARRAY_SEGMENT_RE.match(head)
    if arr_match:
        key   = arr_match.group(1)
        index = arr_match.group(2)

        value = obj.get(key) if isinstance(obj, dict) else None
        if not isinstance(value, list):
            return None

        if index == "*":
            # Wildcard: apply rest to every element
            if rest:
                return [_resolve_path(item, rest) for item in value]
            return value  # return the whole list

        else:
            try:
                item = value[int(index)]
            except (IndexError, TypeError):
                return None
            return _resolve_path(item, rest) if rest else item

    # ── Simple key ──
    if isinstance(obj, dict):
        value = obj.get(head)
    else:
        return None

    return _resolve_path(value, rest) if rest else value


# ─── Normalization Handlers ────────────────────────────────────────────────────

def _normalize_e164(value: Any) -> Any:
    """Normalize a phone string to E.164 format."""
    if value is None:
        return None
    if isinstance(value, list):
        return [_normalize_e164(v) for v in value]
    phone = str(value)
    digits = re.sub(r"[^\d+]", "", phone)
    if not digits.startswith("+"):
        digits = "+" + digits
    return digits


def _normalize_canonical_skill(value: Any) -> Any:
    """Match skill name(s) against the canonical skill list."""
    if value is None:
        return None
    if isinstance(value, list):
        return [_normalize_canonical_skill(v) for v in value]
    normalized = CANONICAL_SKILL_MAP.get(str(value).lower().strip())
    return normalized if normalized else str(value)


def _apply_normalization(value: Any, normalize: str) -> Any:
    """Dispatch to the correct normalization function."""
    n = normalize.lower()
    if n == "e164":
        return _normalize_e164(value)
    elif n == "canonical":
        return _normalize_canonical_skill(value)
    elif n == "lowercase":
        if isinstance(value, str):
            return value.lower()
        if isinstance(value, list):
            return [v.lower() if isinstance(v, str) else v for v in value]
        return value
    elif n == "uppercase":
        if isinstance(value, str):
            return value.upper()
        if isinstance(value, list):
            return [v.upper() if isinstance(v, str) else v for v in value]
        return value
    elif n == "title":
        if isinstance(value, str):
            return value.title()
        return value
    else:
        logger.warning(f"Unknown normalization '{normalize}'; returning value unchanged.")
        return value


# ─── Type Validation ────────────────────────────────────────────────────────────

def _validate_type(value: Any, expected_type: Optional[str]) -> Tuple[bool, str]:
    """Return (is_valid, error_message). Always passes when expected_type is None."""
    if expected_type is None or value is None:
        return True, ""

    type_checks = {
        "string":  lambda v: isinstance(v, str),
        "number":  lambda v: isinstance(v, (int, float)),
        "boolean": lambda v: isinstance(v, bool),
        "array":   lambda v: isinstance(v, list),
        "object":  lambda v: isinstance(v, dict),
    }
    checker = type_checks.get(expected_type)
    if checker and not checker(value):
        return False, f"Expected type '{expected_type}', got '{type(value).__name__}'"
    return True, ""


# ─── Main Projection Function ──────────────────────────────────────────────────

def project_profile(
    profile_dict: Dict[str, Any],
    config: OutputConfig,
) -> Tuple[Dict[str, Any], List[str]]:
    """
    Apply the OutputConfig projection rules to a canonical profile dict.

    Returns:
        (projected_output, projection_errors)

    The original profile_dict is NEVER mutated.
    """
    # If no fields specified → return canonical record as-is (optionally stripped)
    if not config.fields:
        result = dict(profile_dict)
        if not config.include_provenance:
            result.pop("provenance", None)
        if not config.include_confidence:
            result.pop("confidence", None)
            result.pop("explanations", None)
        return result, []

    result: Dict[str, Any] = {}
    errors: List[str] = []

    for fc in config.fields:
        # 1. Determine source path (from_ overrides path as source)
        source_path: str = fc.from_ if fc.from_ else fc.path

        # 2. Resolve value from canonical record
        value = _resolve_path(profile_dict, source_path)

        # 3. Apply per-field normalization
        if fc.normalize and value is not None:
            value = _apply_normalization(value, fc.normalize)

        # 4. Handle missing value according to on_missing policy
        if value is None:
            if fc.required and config.on_missing == "error":
                msg = f"Required field '{fc.path}' (from '{source_path}') resolved to None"
                errors.append(msg)
                logger.warning(msg)
                # Still write null so the structure is complete
                result[fc.path] = None
            elif config.on_missing == "omit":
                continue  # skip this key entirely
            else:
                # on_missing == "null" (default) or non-required + "error"
                result[fc.path] = None
        else:
            # 5. Runtime type validation
            is_valid, type_err = _validate_type(value, fc.type)
            if not is_valid:
                warn = f"Field '{fc.path}': {type_err}"
                errors.append(warn)
                logger.warning(warn)
            result[fc.path] = value

    # 6. Optionally append provenance / confidence metadata
    if config.include_provenance:
        result["_provenance"] = profile_dict.get("provenance", [])

    if config.include_confidence:
        result["_confidence"] = profile_dict.get("overall_confidence", 0.0)

    return result, errors


def project_batch(
    profiles: List[Dict[str, Any]],
    config: OutputConfig,
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """
    Apply projection to a batch of canonical profile dicts.
    Returns (list_of_projected, all_errors).
    """
    all_projected: List[Dict[str, Any]] = []
    all_errors: List[str] = []

    for i, profile_dict in enumerate(profiles):
        projected, errs = project_profile(profile_dict, config)
        all_projected.append(projected)
        if errs:
            all_errors.extend([f"[candidate {i+1}] {e}" for e in errs])

    return all_projected, all_errors
