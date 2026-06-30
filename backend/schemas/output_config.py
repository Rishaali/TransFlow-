"""
output_config.py
-----------------
Runtime-configurable output schema.
Keeps a clean separation between the internal canonical record
(CandidateProfile) and the projected output the caller wants.

Example config (JSON):
{
  "fields": [
    { "path": "full_name",     "type": "string",  "required": true },
    { "path": "primary_email", "from": "emails[0]", "type": "string", "required": true },
    { "path": "phone",         "from": "phones[0]", "type": "string", "normalize": "E164" },
    { "path": "skills",        "from": "skills[*].name", "normalize": "canonical" }
  ],
  "include_provenance": false,
  "include_confidence": true,
  "on_missing": "null"
}
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Literal


class FieldConfig(BaseModel):
    """Configuration for a single projected output field."""

    # Output field name in the projected result
    path: str

    # Optional: source path in the canonical record (JSON-path-like).
    # Supports:
    #   "emails[0]"        → first email
    #   "phones[0]"        → first phone
    #   "skills[*]"        → full skills list
    #   "skills[*].name"   → list of skill names only
    #   "location.city"    → nested field
    # If omitted, `path` is used as the source key directly.
    from_: Optional[str] = Field(None, alias="from")

    # Expected output type for runtime validation
    type: Optional[Literal["string", "number", "boolean", "array", "object"]] = None

    # Whether this field is required (affects on_missing behaviour)
    required: bool = False

    # Per-field normalization to apply AFTER extraction
    #   "E164"      → phone number to E.164 format
    #   "canonical" → skill name matched against canonical list
    #   "lowercase" → lowercase the string value
    #   "uppercase" → uppercase the string value
    #   "title"     → title-case the string value
    normalize: Optional[str] = None

    class Config:
        populate_by_name = True  # allow both "from" and "from_"


class OutputConfig(BaseModel):
    """
    Runtime output configuration.
    Passed as a JSON string in the `output_config` multipart form field.
    """

    # Ordered list of fields to include in the projected output.
    # If empty / omitted, the full canonical record is returned as-is.
    fields: List[FieldConfig] = Field(default_factory=list)

    # Include the provenance array in the projected output
    include_provenance: bool = False

    # Include the overall_confidence score in the projected output
    include_confidence: bool = True

    # What to do when a value resolves to None / is missing:
    #   "null"  → include the key with a null value
    #   "omit"  → skip the key entirely
    #   "error" → record the field as a projection error
    on_missing: Literal["null", "omit", "error"] = "null"
