import time
import uuid
import logging
import re
import json
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from typing import List, Dict, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger("app.main")

# Import schemas and services
from backend.schemas.candidate import (
    CandidateProfile, BatchProcessingResponse,
    ExplanationModel, ConfidenceBreakdown, ProfileMetadata,
    LocationModel, LinksModel, SkillItem, ExperienceItem,
    EducationItem, ProvenanceItem, LanguageItem
)
from backend.services.parser import parse_csv_to_generator
from backend.services.validator import validate_record
from backend.services.transformer import transform_record
from backend.services.confidence import calculate_profile_confidence
from backend.services.explanation import generate_explanations
from backend.services.exporter import export_profile_to_json_str
from backend.services.resume_parser import parse_resume
from backend.schemas.output_config import OutputConfig
from backend.services.projector import project_batch

app = FastAPI(
    title="Candidate Profile Normalization API",
    description="API to extract, clean, normalize, merge and explain candidate profiles from CSV or Resume files",
    version="2.0.0"
)

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Helpers ────────────────────────────────────────────────────────────────────

PHONE_E164_RE = re.compile(r"^\+?\d[\d\s\-().]{6,18}\d$")

def to_e164(phone: str) -> str:
    """Best-effort E.164 normalization: strip spaces/dashes, prefix + if missing."""
    digits = re.sub(r"[^\d+]", "", phone)
    if not digits.startswith("+"):
        digits = "+" + digits
    return digits

def calc_years_experience(experience: List[Dict[str, Any]]) -> Optional[float]:
    """Calculate total years of experience from experience items with YYYY-MM dates."""
    import datetime
    total_months = 0
    now = datetime.date.today()
    for exp in experience:
        start_str = exp.get("start") or exp.get("start_date")
        end_str   = exp.get("end")   or exp.get("end_date")
        if not start_str:
            continue
        try:
            sy, sm = (int(x) for x in (start_str[:7] + "-01").split("-")[:2])
            if end_str and end_str.lower() not in ("present", "current", "now", ""):
                ey, em = (int(x) for x in (end_str[:7] + "-01").split("-")[:2])
            else:
                ey, em = now.year, now.month
            total_months += (ey - sy) * 12 + (em - sm)
        except Exception:
            continue
    return round(total_months / 12, 1) if total_months > 0 else None

def build_provenance_from_ops(ops: Dict[str, List[str]], source_type: str) -> List[Dict[str, Any]]:
    """Build provenance list from transformer ops dict."""
    provenance = []
    for field, op_list in ops.items():
        if not op_list:
            continue
        method = "direct_map"
        for op in op_list:
            op_lower = op.lower()
            if "inferred" in op_lower or "merged" in op_lower:
                method = "inferred"
            elif "standardized" in op_lower or "normalized" in op_lower:
                method = "normalization"
            elif "removed" in op_lower:
                method = "cleaning"
        provenance.append({"field": field, "source": source_type, "method": method})
    return provenance

def build_canonical_profile_from_csv(
    cleaned: Dict[str, Any],
    ops: Dict[str, List[str]],
    stats: Dict[str, int],
    overall_score: float,
    breakdown: Dict[str, float],
    explanations: Dict[str, Any],
    validation_warnings: List[str],
    processing_time_ms: float,
    candidate_count: int,
) -> CandidateProfile:
    """Build a CandidateProfile with the new canonical schema from cleaned CSV data."""

    # emails: wrap single email in list
    raw_email = cleaned.get("email")
    emails = [raw_email] if raw_email else []

    # phones: wrap single phone in list, normalize
    raw_phone = cleaned.get("phone")
    phones = []
    if raw_phone:
        phones = [to_e164(raw_phone)]

    # location: parse from string
    raw_location = cleaned.get("location") or ""
    loc_parts = [p.strip() for p in raw_location.replace(",", "|").split("|") if p.strip()]
    location = LocationModel(
        city=loc_parts[0] if len(loc_parts) > 0 else None,
        region=loc_parts[1] if len(loc_parts) > 1 else None,
        country=loc_parts[2] if len(loc_parts) > 2 else None,
    )

    # links: detect linkedin/github in urls list
    raw_urls: List[str] = cleaned.get("urls") or []
    linkedin = next((u for u in raw_urls if "linkedin" in u.lower()), None)
    github   = next((u for u in raw_urls if "github"   in u.lower()), None)
    portfolio = next((u for u in raw_urls if u not in [linkedin, github] and any(k in u.lower() for k in ["portfolio", "personal", "me.", "dev."])), None)
    other_links = [u for u in raw_urls if u not in [linkedin, github, portfolio] and u]
    links = LinksModel(linkedin=linkedin, github=github, portfolio=portfolio, other=other_links)

    # skills: convert list[str] → list[SkillItem]
    raw_skills: List[str] = cleaned.get("skills") or []
    skills = [SkillItem(name=s, confidence=90.0, sources=["csv"]) for s in raw_skills]

    # experience: map old schema → new ExperienceItem
    raw_exp = cleaned.get("experience") or []
    experience = []
    for e in raw_exp:
        experience.append(ExperienceItem(
            company=e.get("company"),
            title=e.get("job_title"),
            start=e.get("start_date"),
            end=e.get("end_date"),
            summary=e.get("description"),
        ))

    # education: map old schema → new EducationItem
    raw_edu = cleaned.get("education") or []
    education = []
    for e in raw_edu:
        education.append(EducationItem(
            institution=e.get("institution"),
            degree=e.get("degree"),
            field=None,
            end_year=e.get("graduation_year"),
        ))

    # languages
    raw_langs = cleaned.get("languages") or []
    languages = [LanguageItem(language=l.get("language", ""), proficiency=l.get("proficiency")) for l in raw_langs]

    # certifications
    certifications: List[str] = cleaned.get("certifications") or []

    # provenance
    provenance_list = build_provenance_from_ops(ops, "csv")
    provenance = [ProvenanceItem(**p) for p in provenance_list]

    # years_experience: prefer directly extracted value (e.g. "Experience: 7 Years" in CSV)
    # fall back to calculating from start/end dates if not present
    years_exp = cleaned.get("years_experience")
    if years_exp is None:
        years_exp = calc_years_experience([e.model_dump() for e in experience])

    # headline: first job title as headline
    headline = experience[0].title if experience else None

    meta = ProfileMetadata(
        processing_time_ms=round(processing_time_ms / max(1, candidate_count), 2),
        fields_normalized=stats.get("normalized", 0),
        fields_corrected=stats.get("corrected", 0),
        fields_missing=stats.get("missing", 0),
        fields_inferred=stats.get("inferred", 0),
        overall_confidence=overall_score,
        source_type="csv",
        warnings=validation_warnings,
    )

    return CandidateProfile(
        candidate_id=str(uuid.uuid4()),
        full_name=cleaned.get("full_name"),
        emails=emails,
        phones=phones,
        location=location,
        links=links,
        headline=headline,
        years_experience=years_exp,
        skills=skills,
        experience=experience,
        education=education,
        certifications=certifications,
        languages=languages,
        provenance=provenance,
        overall_confidence=overall_score,
        confidence=ConfidenceBreakdown(score=overall_score, breakdown=breakdown),
        explanations=explanations,
        metadata=meta,
    )


def build_canonical_profile_from_resume(
    parsed: Dict[str, Any],
    filename: str,
    processing_time_ms: float,
) -> CandidateProfile:
    """Build a CandidateProfile with the canonical schema from parsed resume data."""

    source_type = parsed.get("_source_type", "resume_pdf")

    emails = parsed.get("emails") or []
    phones_raw = parsed.get("phones") or []
    phones = [to_e164(p) for p in phones_raw]

    loc_data = parsed.get("location") or {}
    location = LocationModel(
        city=loc_data.get("city"),
        region=loc_data.get("region"),
        country=loc_data.get("country"),
    )

    lk = parsed.get("links") or {}
    links = LinksModel(
        linkedin=lk.get("linkedin"),
        github=lk.get("github"),
        portfolio=lk.get("portfolio"),
        other=lk.get("other") or [],
    )

    # Skills from resume_parser already formatted as {name, confidence, sources}
    raw_skills = parsed.get("skills_raw") or []
    skills = [SkillItem(name=s["name"], confidence=s.get("confidence", 85.0), sources=s.get("sources", [source_type])) for s in raw_skills]

    raw_exp = parsed.get("experience_raw") or []
    experience = [ExperienceItem(**e) for e in raw_exp]

    raw_edu = parsed.get("education_raw") or []
    education = [EducationItem(**e) for e in raw_edu]

    certifications = parsed.get("certifications") or []
    raw_langs = parsed.get("languages") or []
    languages = [LanguageItem(language=l.get("language", ""), proficiency=l.get("proficiency")) for l in raw_langs]

    # provenance: all fields from resume
    provenance = [
        ProvenanceItem(field="full_name", source=source_type, method="heuristic"),
        ProvenanceItem(field="emails", source=source_type, method="regex"),
        ProvenanceItem(field="phones", source=source_type, method="regex"),
        ProvenanceItem(field="links", source=source_type, method="regex"),
        ProvenanceItem(field="skills", source=source_type, method="keyword_match"),
        ProvenanceItem(field="experience", source=source_type, method="section_parse"),
        ProvenanceItem(field="education", source=source_type, method="section_parse"),
    ]

    years_exp = calc_years_experience([e.model_dump() for e in experience])
    headline = parsed.get("headline")

    # Simple confidence: based on completeness
    filled_fields = sum([
        bool(parsed.get("full_name")),
        bool(emails),
        bool(phones),
        bool(skills),
        bool(experience),
        bool(education),
    ])
    overall_score = round((filled_fields / 6) * 100, 2)

    meta = ProfileMetadata(
        processing_time_ms=round(processing_time_ms, 2),
        fields_normalized=len(skills),
        fields_corrected=0,
        fields_missing=6 - filled_fields,
        fields_inferred=0,
        overall_confidence=overall_score,
        source_type=source_type,
        warnings=[],
    )

    return CandidateProfile(
        candidate_id=str(uuid.uuid4()),
        full_name=parsed.get("full_name"),
        emails=emails,
        phones=phones,
        location=location,
        links=links,
        headline=headline,
        years_experience=years_exp,
        skills=skills,
        experience=experience,
        education=education,
        certifications=certifications,
        languages=languages,
        provenance=provenance,
        overall_confidence=overall_score,
        confidence=ConfidenceBreakdown(score=overall_score, breakdown={}),
        explanations={},
        metadata=meta,
    )


# ─── Output Config Helper ────────────────────────────────────────────────────────

def _parse_output_config(output_config_str: Optional[str]) -> Optional[OutputConfig]:
    """
    Parse the optional output_config JSON form field.
    Returns None when no config is supplied (full canonical output).
    """
    if not output_config_str or not output_config_str.strip():
        return None
    try:
        data = json.loads(output_config_str)
        return OutputConfig.model_validate(data)
    except Exception as e:
        logger.warning(f"Invalid output_config JSON — falling back to canonical output: {e}")
        return None


def _canonical_fields() -> set:
    """Fields to include in the default API response (matches the schema picture)."""
    return {
        "candidate_id", "full_name", "emails", "phones",
        "location", "links", "headline", "years_experience",
        "skills", "experience", "education", "provenance", "overall_confidence",
    }


def _apply_projection(
    candidates: List[CandidateProfile],
    config: Optional[OutputConfig],
    response_base: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Serialize candidates to the canonical 13-field schema.
    If an OutputConfig with custom fields is provided, also include
    a 'projected_candidates' key with the shaped output.
    """
    canonical = _canonical_fields()
    candidate_dicts = []
    for c in candidates:
        d = c.model_dump()
        d["experience"] = d.get("years_experience")
        candidate_dicts.append({k: v for k, v in d.items() if k in canonical})

    if config is None or not config.fields:
        response_base["candidates"] = candidate_dicts
        return response_base

    # Project through the configured output schema
    projected, proj_errors = project_batch([c.model_dump() for c in candidates], config)
    response_base["candidates"]           = candidate_dicts
    response_base["projected_candidates"] = projected
    if proj_errors:
        response_base["projection_errors"] = proj_errors
        logger.warning(f"{len(proj_errors)} projection error(s) encountered.")
    logger.info(
        f"Projection applied: {len(config.fields)} field(s) selected, "
        f"on_missing='{config.on_missing}', "
        f"provenance={config.include_provenance}, "
        f"confidence={config.include_confidence}"
    )
    return response_base


# ─── Health Check ────────────────────────────────────────────────────────────────

@app.get("/api/health")
async def health_check():
    return {"status": "healthy", "timestamp": time.time(), "version": "2.0.0"}


# ─── Technical Design PDF Download ───────────────────────────────────────────────

@app.get("/api/download/technical-design")
async def download_technical_design():
    """Serve the pre-generated technical design one-pager PDF for download."""
    import os
    from fastapi.responses import FileResponse
    pdf_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "TransFlow_TechnicalDesign_Eightfold.pdf"
    )
    if not os.path.exists(pdf_path):
        # Regenerate on-the-fly if missing
        try:
            import subprocess, sys
            gen_script = os.path.join(os.path.dirname(pdf_path), "generate_design_pdf.py")
            subprocess.run([sys.executable, gen_script], check=True, timeout=30)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"PDF generation failed: {e}")
    return FileResponse(
        path=pdf_path,
        filename="TransFlow_TechnicalDesign_Eightfold.pdf",
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=TransFlow_TechnicalDesign_Eightfold.pdf"}
    )


# ─── CSV Upload ─────────────────────────────────────────────────────────────────

@app.post("/api/upload")
async def upload_csv(
    file: UploadFile = File(...),
    output_config: Optional[str] = Form(None),
):
    """
    Upload a Recruiter CSV export, parse, clean, normalize, merge,
    and return sorted candidate profiles (descending by confidence).
    """
    logger.info("Stage: Input loaded [CSV]")

    if not file.filename.lower().endswith(".csv"):
        return JSONResponse(status_code=400, content={
            "status": "error", "error": "INVALID_FILE_TYPE",
            "message": "Only CSV files are supported.",
            "details": f"File '{file.filename}' does not have a .csv extension."
        })

    start_time = time.perf_counter()

    try:
        content_bytes = await file.read()
    except Exception as e:
        return JSONResponse(status_code=500, content={
            "status": "error", "error": "READ_ERROR",
            "message": "Could not read the uploaded file.", "details": str(e)
        })

    candidates: List[CandidateProfile] = []
    errors: List[Dict[str, Any]] = []
    total_normalized = total_corrected = total_missing = total_inferred = 0

    try:
        generator = parse_csv_to_generator(content_bytes)
        logger.info("Stage: CSV parsed")

        row_idx = 0
        for raw_record in generator:
            row_idx += 1
            original_row = raw_record.get("_original_row", raw_record)

            is_valid, validation_errors, validation_warnings = validate_record(raw_record)

            if not is_valid:
                logger.warning(f"Row {row_idx} validation failed: {validation_errors}")
                errors.append({
                    "row_index": row_idx,
                    "errors": validation_errors,
                    "warnings": validation_warnings,
                    "original_data": original_row
                })
                continue

            cleaned, ops, stats = transform_record(raw_record)

            total_normalized += stats["normalized"]
            total_corrected  += stats["corrected"]
            total_missing    += stats["missing"]
            total_inferred   += stats["inferred"]

            overall_score, breakdown, conf_explanations = calculate_profile_confidence(
                cleaned, ops, validation_warnings
            )

            explanations = generate_explanations(
                original_row, cleaned, ops, breakdown, conf_explanations, validation_warnings
            )

            end_time_tmp = time.perf_counter()
            processing_ms_tmp = round((end_time_tmp - start_time) * 1000, 2)

            profile = build_canonical_profile_from_csv(
                cleaned, ops, stats, overall_score, breakdown,
                explanations, validation_warnings,
                processing_ms_tmp, max(1, row_idx)
            )
            candidates.append(profile)

        # Sort by confidence descending
        candidates.sort(key=lambda c: c.overall_confidence, reverse=True)

    except Exception as e:
        logger.exception("Pipeline error in CSV processing")
        return JSONResponse(status_code=400, content={
            "status": "error", "error": "PIPELINE_ERROR",
            "message": "An error occurred while processing the CSV file.",
            "details": str(e)
        })

    end_time = time.perf_counter()
    processing_time_ms = round((end_time - start_time) * 1000, 2)

    for cand in candidates:
        if cand.metadata:
            cand.metadata.processing_time_ms = round(processing_time_ms / max(1, len(candidates)), 2)

    success_records = len(candidates)
    failed_records  = len(errors)
    total_records   = success_records + failed_records
    avg_confidence  = round(sum(c.overall_confidence for c in candidates) / success_records, 2) if success_records > 0 else 0.0

    statistics = {
        "fields_normalized": total_normalized,
        "fields_corrected":  total_corrected,
        "fields_missing":    total_missing,
        "fields_inferred":   total_inferred,
        "average_confidence": avg_confidence,
    }

    logger.info(f"Stage: Complete — {success_records} profiles, avg confidence {avg_confidence}%")

    cfg = _parse_output_config(output_config)
    response = _apply_projection(
        candidates, cfg,
        {
            "status": "success",
            "processing_time_ms": processing_time_ms,
            "total_records": total_records,
            "success_records": success_records,
            "failed_records": failed_records,
            "overall_confidence": avg_confidence,
            "statistics": statistics,
            "errors": errors,
        }
    )
    return JSONResponse(content=response)


# ─── Single Resume Upload ────────────────────────────────────────────────────────

@app.post("/api/upload-resume")
async def upload_resume(
    file: UploadFile = File(...),
    output_config: Optional[str] = Form(None),
):
    """
    Upload a single PDF or DOCX resume, extract, clean, normalize,
    and return a single candidate profile.
    """
    logger.info(f"Stage: Input loaded [Resume] — {file.filename}")

    ext = (file.filename or "").lower().rsplit(".", 1)[-1]
    if ext not in ("pdf", "docx", "doc"):
        return JSONResponse(status_code=400, content={
            "status": "error", "error": "INVALID_FILE_TYPE",
            "message": "Only PDF and DOCX resume files are supported.",
            "details": f"File '{file.filename}' has unsupported extension .{ext}"
        })

    start_time = time.perf_counter()

    try:
        content_bytes = await file.read()
    except Exception as e:
        return JSONResponse(status_code=500, content={
            "status": "error", "error": "READ_ERROR",
            "message": "Could not read the uploaded file.", "details": str(e)
        })

    try:
        parsed = parse_resume(content_bytes, file.filename)
        end_time = time.perf_counter()
        processing_time_ms = round((end_time - start_time) * 1000, 2)

        profile = build_canonical_profile_from_resume(parsed, file.filename, processing_time_ms)

        avg_confidence = profile.overall_confidence

        cfg = _parse_output_config(output_config)
        response = _apply_projection(
            [profile], cfg,
            {
                "status": "success",
                "processing_time_ms": processing_time_ms,
                "total_records": 1,
                "success_records": 1,
                "failed_records": 0,
                "overall_confidence": avg_confidence,
                "statistics": {
                    "fields_normalized": len(profile.skills),
                    "fields_corrected": 0,
                    "fields_missing": profile.metadata.fields_missing if profile.metadata else 0,
                    "fields_inferred": 0,
                    "average_confidence": avg_confidence,
                },
                "errors": [],
            }
        )
        return JSONResponse(content=response)
    except Exception as e:
        logger.exception(f"Resume processing failed: {file.filename}")
        return JSONResponse(status_code=400, content={
            "status": "error", "error": "RESUME_PARSE_ERROR",
            "message": "Failed to extract candidate profile from resume.",
            "details": str(e)
        })


# ─── Bulk Resume Folder Upload ───────────────────────────────────────────────────

@app.post("/api/upload-resume-folder")
async def upload_resume_folder(
    files: List[UploadFile] = File(...),
    output_config: Optional[str] = Form(None),
):
    """
    Upload multiple PDF/DOCX resume files (e.g., from a folder).
    Processes each, merges duplicate candidates, and returns all profiles
    sorted by confidence descending.
    """
    logger.info(f"Stage: Input loaded [Bulk Resume] — {len(files)} files")

    if not files:
        return JSONResponse(status_code=400, content={
            "status": "error", "error": "NO_FILES",
            "message": "No files were uploaded."
        })

    start_time = time.perf_counter()
    candidates: List[CandidateProfile] = []
    errors: List[Dict[str, Any]] = []

    for file in files:
        ext = (file.filename or "").lower().rsplit(".", 1)[-1]
        if ext not in ("pdf", "docx", "doc"):
            errors.append({
                "row_index": 0,
                "errors": [f"Unsupported file type: .{ext}"],
                "warnings": [],
                "original_data": {"filename": file.filename}
            })
            continue

        try:
            content_bytes = await file.read()
            parsed = parse_resume(content_bytes, file.filename)
            file_end = time.perf_counter()
            profile = build_canonical_profile_from_resume(
                parsed, file.filename,
                round((file_end - start_time) * 1000, 2)
            )
            candidates.append(profile)
        except Exception as e:
            logger.warning(f"Failed to parse resume '{file.filename}': {e}")
            errors.append({
                "row_index": 0,
                "errors": [str(e)],
                "warnings": [],
                "original_data": {"filename": file.filename}
            })

    # Sort candidates by confidence descending
    candidates.sort(key=lambda c: c.overall_confidence, reverse=True)

    end_time = time.perf_counter()
    processing_time_ms = round((end_time - start_time) * 1000, 2)

    success_records = len(candidates)
    failed_records  = len(errors)
    total_records   = success_records + failed_records
    avg_confidence  = round(sum(c.overall_confidence for c in candidates) / success_records, 2) if success_records > 0 else 0.0

    cfg = _parse_output_config(output_config)
    response = _apply_projection(
        candidates, cfg,
        {
            "status": "success",
            "processing_time_ms": processing_time_ms,
            "total_records": total_records,
            "success_records": success_records,
            "failed_records": failed_records,
            "overall_confidence": avg_confidence,
            "statistics": {
                "fields_normalized": sum(c.metadata.fields_normalized if c.metadata else 0 for c in candidates),
                "fields_corrected": 0,
                "fields_missing": sum(c.metadata.fields_missing if c.metadata else 0 for c in candidates),
                "fields_inferred": 0,
                "average_confidence": avg_confidence,
            },
            "errors": errors,
        }
    )
    return JSONResponse(content=response)


# ─── Combined CSV + Resume Upload ───────────────────────────────────────────────

@app.post("/api/upload-combined")
async def upload_combined(
    file: Optional[UploadFile] = File(None),
    resumes: Optional[List[UploadFile]] = File(None),
    output_config: Optional[str] = Form(None),
):
    """
    Simultaneously upload a CSV file and multiple resumes.
    Processes both inputs, combines profiles, merges duplicates,
    projects through custom schema config if supplied, and returns them.
    """
    logger.info("Stage: Input loaded [Combined Upload]")
    
    has_csv = file is not None and bool(file.filename)
    has_resumes = resumes is not None and len([r for r in resumes if r.filename]) > 0
    
    if not has_csv and not has_resumes:
        return JSONResponse(status_code=400, content={
            "status": "error", "error": "NO_FILES",
            "message": "At least one CSV file or candidate resume must be uploaded for processing."
        })
        
    start_time = time.perf_counter()
    candidates: List[CandidateProfile] = []
    errors: List[Dict[str, Any]] = []
    
    # 1. Process CSV File if uploaded
    if file and file.filename:
        logger.info(f"Processing CSV file in combined upload: {file.filename}")
        if not file.filename.lower().endswith(".csv"):
            return JSONResponse(status_code=400, content={
                "status": "error", "error": "INVALID_FILE_TYPE",
                "message": "Only CSV files are supported for the CSV upload part."
            })
        try:
            content_bytes = await file.read()
            generator = parse_csv_to_generator(content_bytes)
            row_idx = 0
            for raw_record in generator:
                row_idx += 1
                original_row = raw_record.get("_original_row", raw_record)
                is_valid, validation_errors, validation_warnings = validate_record(raw_record)
                
                if not is_valid:
                    errors.append({
                        "row_index": row_idx,
                        "errors": validation_errors,
                        "warnings": validation_warnings,
                        "original_data": original_row
                    })
                    continue
                    
                cleaned, ops, stats = transform_record(raw_record)
                overall_score, breakdown, conf_explanations = calculate_profile_confidence(
                    cleaned, ops, validation_warnings
                )
                explanations = generate_explanations(
                    original_row, cleaned, ops, breakdown, conf_explanations, validation_warnings
                )
                
                end_time_tmp = time.perf_counter()
                processing_ms_tmp = round((end_time_tmp - start_time) * 1000, 2)
                
                profile = build_canonical_profile_from_csv(
                    cleaned, ops, stats, overall_score, breakdown,
                    explanations, validation_warnings,
                    processing_ms_tmp, 1
                )
                candidates.append(profile)
        except Exception as e:
            logger.warning(f"Combined Upload CSV parsing failed: {e}")
            errors.append({
                "row_index": 0,
                "errors": [f"CSV parsing error: {str(e)}"],
                "warnings": [],
                "original_data": {"filename": file.filename}
            })
            
    # 2. Process Resume Files if uploaded
    if resumes:
        logger.info(f"Processing {len(resumes)} resumes in combined upload")
        for resume in resumes:
            if not resume.filename:
                continue
            ext = (resume.filename or "").lower().rsplit(".", 1)[-1]
            if ext not in ("pdf", "docx", "doc"):
                errors.append({
                    "row_index": 0,
                    "errors": [f"Unsupported resume file type: .{ext}"],
                    "warnings": [],
                    "original_data": {"filename": resume.filename}
                })
                continue
            try:
                content_bytes = await resume.read()
                parsed = parse_resume(content_bytes, resume.filename)
                file_end = time.perf_counter()
                profile = build_canonical_profile_from_resume(
                    parsed, resume.filename,
                    round((file_end - start_time) * 1000, 2)
                )
                candidates.append(profile)
            except Exception as e:
                logger.warning(f"Failed to parse combined upload resume '{resume.filename}': {e}")
                errors.append({
                    "row_index": 0,
                    "errors": [str(e)],
                    "warnings": [],
                    "original_data": {"filename": resume.filename}
                })
                
    # 3. Merge duplicate profiles
    if candidates:
        from backend.services.merger import merge_duplicate_candidates
        candidates = merge_duplicate_candidates(candidates)
        
    # Sort candidates by confidence descending
    candidates.sort(key=lambda c: c.overall_confidence, reverse=True)
    
    end_time = time.perf_counter()
    processing_time_ms = round((end_time - start_time) * 1000, 2)
    
    success_records = len(candidates)
    failed_records  = len(errors)
    total_records   = success_records + failed_records
    avg_confidence  = round(sum(c.overall_confidence for c in candidates) / success_records, 2) if success_records > 0 else 0.0
    
    statistics = {
        "fields_normalized": sum(c.metadata.fields_normalized if c.metadata else 0 for c in candidates),
        "fields_corrected": sum(c.metadata.fields_corrected if c.metadata else 0 for c in candidates),
        "fields_missing": sum(c.metadata.fields_missing if c.metadata else 0 for c in candidates),
        "fields_inferred": sum(c.metadata.fields_inferred if c.metadata else 0 for c in candidates),
        "average_confidence": avg_confidence,
    }
    
    cfg = _parse_output_config(output_config)
    response = _apply_projection(
        candidates, cfg,
        {
            "status": "success",
            "processing_time_ms": processing_time_ms,
            "total_records": total_records,
            "success_records": success_records,
            "failed_records": failed_records,
            "overall_confidence": avg_confidence,
            "statistics": statistics,
            "errors": errors,
        }
    )
    return JSONResponse(content=response)

