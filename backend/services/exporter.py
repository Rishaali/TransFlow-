import json
import logging
from typing import Dict, Any, Union, List
from backend.schemas.candidate import CandidateProfile

logger = logging.getLogger("app.services.exporter")

def export_profile_to_json_str(profile: Union[CandidateProfile, Dict[str, Any], List[CandidateProfile]]) -> str:
    """
    Serializes a CandidateProfile or list of profiles into a pretty-formatted JSON string.
    """
    try:
        if isinstance(profile, list):
            serialized_list = []
            for p in profile:
                if isinstance(p, CandidateProfile):
                    serialized_list.append(p.model_dump())
                else:
                    serialized_list.append(p)
            return json.dumps(serialized_list, indent=2, ensure_ascii=False)
            
        elif isinstance(profile, CandidateProfile):
            return json.dumps(profile.model_dump(), indent=2, ensure_ascii=False)
            
        return json.dumps(profile, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.error(f"Failed to export profile to JSON string: {e}")
        raise ValueError(f"Failed to serialize profile: {e}")
