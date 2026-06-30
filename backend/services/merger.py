import logging
import re
from typing import List, Dict, Any, Tuple
from backend.schemas.candidate import (
    CandidateProfile, LocationModel, LinksModel, SkillItem,
    ExperienceItem, EducationItem, ProvenanceItem, LanguageItem,
    ConfidenceBreakdown, ProfileMetadata
)
from backend.services.confidence import calculate_profile_confidence
from backend.services.explanation import generate_explanations

logger = logging.getLogger("app.services.merger")

def _normalize_name(name: str) -> str:
    """Normalize name to alphanumeric lowercase for robust duplicate check."""
    if not name:
        return ""
    return re.sub(r"[^\w]", "", name.lower().strip())

def merge_duplicate_candidates(profiles: List[CandidateProfile]) -> List[CandidateProfile]:
    """
    Identifies duplicate candidates by:
      1. Matching email addresses (case-insensitive)
      2. Matching names (alphanumeric lowercase)
    Merges their fields intelligently and recalculates the profile confidence score.
    """
    if not profiles:
        return []

    merged_profiles: List[CandidateProfile] = []
    
    for p in profiles:
        # Try to find an existing profile to merge with
        duplicate: CandidateProfile = None
        
        # 1. Check email match
        p_emails = {e.lower().strip() for e in p.emails if e}
        if p_emails:
            for existing in merged_profiles:
                ex_emails = {e.lower().strip() for e in existing.emails if e}
                if p_emails.intersection(ex_emails):
                    duplicate = existing
                    break
                    
        # 2. Check name match (if no email match found yet)
        if not duplicate and p.full_name:
            p_norm_name = _normalize_name(p.full_name)
            for existing in merged_profiles:
                if existing.full_name and _normalize_name(existing.full_name) == p_norm_name:
                    duplicate = existing
                    break
                    
        if duplicate:
            # Merge candidate profile data into duplicate
            logger.info(f"Merging duplicate profile for: {p.full_name or 'Unnamed'}")
            
            # Merge emails
            all_emails = list(dict.fromkeys(duplicate.emails + p.emails))
            duplicate.emails = [e for e in all_emails if e]
            
            # Merge phones
            all_phones = list(dict.fromkeys(duplicate.phones + p.phones))
            duplicate.phones = [ph for ph in all_phones if ph]
            
            # Merge location (keep populated fields)
            duplicate.location.city = duplicate.location.city or p.location.city
            duplicate.location.region = duplicate.location.region or p.location.region
            duplicate.location.country = duplicate.location.country or p.location.country
            
            # Merge links
            duplicate.links.linkedin = duplicate.links.linkedin or p.links.linkedin
            duplicate.links.github = duplicate.links.github or p.links.github
            duplicate.links.portfolio = duplicate.links.portfolio or p.links.portfolio
            all_other_links = list(dict.fromkeys(duplicate.links.other + p.links.other))
            duplicate.links.other = [l for l in all_other_links if l]
            
            # Merge headline & years of experience
            duplicate.headline = duplicate.headline or p.headline
            if duplicate.years_experience is None:
                duplicate.years_experience = p.years_experience
            elif p.years_experience is not None:
                duplicate.years_experience = max(duplicate.years_experience, p.years_experience)
                
            # Merge skills (deduplicate, keeping the highest confidence, combining sources)
            skills_map: Dict[str, SkillItem] = {s.name.lower(): s for s in duplicate.skills}
            for s in p.skills:
                k = s.name.lower()
                if k in skills_map:
                    existing_skill = skills_map[k]
                    # Keep highest confidence
                    existing_skill.confidence = max(existing_skill.confidence, s.confidence)
                    # Combine sources
                    existing_skill.sources = list(set(existing_skill.sources + s.sources))
                else:
                    skills_map[k] = s
            duplicate.skills = list(skills_map.values())
            
            # Merge experience (deduplicate by normalized company and title)
            exp_map: Dict[str, ExperienceItem] = {}
            for exp in (duplicate.experience + p.experience):
                key = f"{_normalize_name(exp.company or '')}|{_normalize_name(exp.title or '')}"
                if key not in exp_map:
                    exp_map[key] = exp
                else:
                    existing_exp = exp_map[key]
                    existing_exp.start = existing_exp.start or exp.start
                    existing_exp.end = existing_exp.end or exp.end
                    existing_exp.summary = existing_exp.summary or exp.summary
            duplicate.experience = list(exp_map.values())
            
            # Merge education (deduplicate by normalized institution and degree)
            edu_map: Dict[str, EducationItem] = {}
            for edu in (duplicate.education + p.education):
                key = f"{_normalize_name(edu.institution or '')}|{_normalize_name(edu.degree or '')}"
                if key not in edu_map:
                    edu_map[key] = edu
                else:
                    existing_edu = edu_map[key]
                    existing_edu.field = existing_edu.field or edu.field
                    existing_edu.end_year = existing_edu.end_year or edu.end_year
            duplicate.education = list(edu_map.values())
            
            # Merge certifications
            all_certs = list(dict.fromkeys(duplicate.certifications + p.certifications))
            duplicate.certifications = [c for c in all_certs if c]
            
            # Merge languages
            lang_map: Dict[str, LanguageItem] = {l.language.lower(): l for l in duplicate.languages}
            for l in p.languages:
                k = l.language.lower()
                if k not in lang_map:
                    lang_map[k] = l
                else:
                    existing_lang = lang_map[k]
                    existing_lang.proficiency = existing_lang.proficiency or l.proficiency
            duplicate.languages = list(lang_map.values())
            
            # Merge provenance records
            prov_map: Dict[str, ProvenanceItem] = {f"{prov.field}|{prov.source}": prov for prov in duplicate.provenance}
            for prov in p.provenance:
                key = f"{prov.field}|{prov.source}"
                if key not in prov_map:
                    prov_map[key] = prov
            duplicate.provenance = list(prov_map.values())
            
            # Recompute confidence and explanations using the combined record
            # Flatten to dict for confidence calculations
            cleaned_profile = {
                "full_name": duplicate.full_name,
                "email": duplicate.emails[0] if duplicate.emails else None,
                "phone": duplicate.phones[0] if duplicate.phones else None,
                "location": f"{duplicate.location.city or ''}, {duplicate.location.region or ''}, {duplicate.location.country or ''}".strip(", "),
                "urls": [u for u in [duplicate.links.linkedin, duplicate.links.github, duplicate.links.portfolio] if u] + duplicate.links.other,
                "skills": [s.name for s in duplicate.skills],
                "experience": [{"company": e.company, "job_title": e.title, "start_date": e.start, "end_date": e.end, "description": e.summary} for e in duplicate.experience],
                "education": [{"institution": edu.institution, "degree": edu.degree, "graduation_year": edu.end_year} for edu in duplicate.education],
                "certifications": duplicate.certifications,
                "languages": [{"language": l.language, "proficiency": l.proficiency} for l in duplicate.languages],
            }
            
            # Simple combined ops dictionary
            combined_ops: Dict[str, List[str]] = {}
            all_fields = ["full_name", "email", "phone", "location", "urls", "skills", "experience", "education", "certifications", "languages"]
            for f in all_fields:
                combined_ops[f] = ["Merged from multiple profiles"]
                
            warnings = []
            if duplicate.metadata and duplicate.metadata.warnings:
                warnings.extend(duplicate.metadata.warnings)
            if p.metadata and p.metadata.warnings:
                warnings.extend(p.metadata.warnings)
            warnings = list(set(warnings))
            
            overall_score, breakdown, conf_explanations = calculate_profile_confidence(
                cleaned_profile, combined_ops, warnings
            )
            
            # Update scores
            duplicate.overall_confidence = overall_score
            duplicate.confidence = ConfidenceBreakdown(score=overall_score, breakdown=breakdown)
            
            # Re-generate explanations
            original_row = cleaned_profile  # Use merged profile as base
            explanations = generate_explanations(
                original_row, cleaned_profile, combined_ops, breakdown, conf_explanations, warnings
            )
            duplicate.explanations = explanations
            
            # Update metadata
            if duplicate.metadata:
                duplicate.metadata.source_type = "merged"
                duplicate.metadata.overall_confidence = overall_score
                duplicate.metadata.warnings = warnings
                duplicate.metadata.fields_normalized = len(duplicate.skills)
                duplicate.metadata.fields_missing = sum(1 for v in breakdown.values() if v == 0)
                duplicate.metadata.fields_corrected = sum(1 for o in combined_ops.values() if any("standardized" in x.lower() or "removed" in x.lower() or "parsed" in x.lower() for x in o))
                duplicate.metadata.fields_inferred = sum(1 for o in combined_ops.values() if any("inferred" in x.lower() or "merged" in x.lower() for x in o))
        else:
            merged_profiles.append(p)
            
    return merged_profiles
