const API_BASE_URL = 'http://localhost:8000/api';

// ─── Canonical Schema Types ────────────────────────────────────────────────────

export interface LocationModel {
  city: string | null;
  region: string | null;
  country: string | null;
}

export interface LinksModel {
  linkedin: string | null;
  github: string | null;
  portfolio: string | null;
  other: string[];
}

export interface SkillItem {
  name: string;
  confidence: number;
  sources: string[];
}

export interface ExperienceItem {
  company: string | null;
  title: string | null;
  start: string | null;   // YYYY-MM
  end: string | null;     // YYYY-MM or "Present"
  summary: string | null;
}

export interface EducationItem {
  institution: string | null;
  degree: string | null;
  field: string | null;
  end_year: number | null;
}

export interface LanguageItem {
  language: string;
  proficiency: string | null;
}

export interface ProvenanceItem {
  field: string;
  source: string;
  method: string;
}

export interface ExplanationModel {
  field: string;
  source: string;
  original_value: string | null;
  normalized_value: any;
  operations_applied: string[];
  validation_status: 'VALID' | 'INVALID' | 'MISSING' | 'INFERRED' | 'CORRECTED';
  confidence: number;
  explanation: string;
}

export interface ConfidenceBreakdown {
  score: number;
  breakdown: Record<string, number>;
}

export interface ProfileMetadata {
  processing_time_ms: number;
  fields_normalized: number;
  fields_corrected: number;
  fields_missing: number;
  fields_inferred: number;
  overall_confidence: number;
  source_type: string;
  warnings: string[];
}

export interface CandidateProfile {
  candidate_id: string;
  full_name: string | null;
  emails: string[];
  phones: string[];
  location: LocationModel;
  links: LinksModel;
  headline: string | null;
  years_experience: number | null;
  skills: SkillItem[];
  experience: number | null | any[];
  education: EducationItem[];
  certifications: string[];
  languages: LanguageItem[];
  provenance: ProvenanceItem[];
  overall_confidence: number;
  confidence: ConfidenceBreakdown;
  explanations: Record<string, ExplanationModel>;
  metadata: ProfileMetadata | null;
}

export interface BatchProcessingResponse {
  status: 'success' | 'error';
  processing_time_ms: number;
  total_records: number;
  success_records: number;
  failed_records: number;
  overall_confidence: number;
  statistics: {
    fields_normalized: number;
    fields_corrected: number;
    fields_missing: number;
    fields_inferred: number;
    average_confidence: number;
  };
  candidates: CandidateProfile[];
  projected_candidates?: any[];
  projection_errors?: string[];
  errors: Array<{
    row_index: number;
    errors: string[];
    warnings: string[];
    original_data: Record<string, any>;
  }>;
}

// ─── API Functions ─────────────────────────────────────────────────────────────

async function postFormData(url: string, formData: FormData): Promise<BatchProcessingResponse> {
  const response = await fetch(url, { method: 'POST', body: formData });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.message || data.detail || 'Request failed.');
  }
  return data as BatchProcessingResponse;
}

/** Upload recruiter CSV export */
export async function uploadCSV(file: File, outputConfig?: string): Promise<BatchProcessingResponse> {
  const formData = new FormData();
  formData.append('file', file);
  if (outputConfig) {
    formData.append('output_config', outputConfig);
  }
  try {
    return await postFormData(`${API_BASE_URL}/upload`, formData);
  } catch (error: any) {
    console.error('API uploadCSV error:', error);
    throw error;
  }
}

/** Upload a single PDF or DOCX resume */
export async function uploadResume(file: File, outputConfig?: string): Promise<BatchProcessingResponse> {
  const formData = new FormData();
  formData.append('file', file);
  if (outputConfig) {
    formData.append('output_config', outputConfig);
  }
  try {
    return await postFormData(`${API_BASE_URL}/upload-resume`, formData);
  } catch (error: any) {
    console.error('API uploadResume error:', error);
    throw error;
  }
}

/** Upload multiple PDF/DOCX resume files (bulk folder) */
export async function uploadResumeFolder(files: File[], outputConfig?: string): Promise<BatchProcessingResponse> {
  const formData = new FormData();
  for (const file of files) {
    formData.append('files', file);
  }
  if (outputConfig) {
    formData.append('output_config', outputConfig);
  }
  try {
    return await postFormData(`${API_BASE_URL}/upload-resume-folder`, formData);
  } catch (error: any) {
    console.error('API uploadResumeFolder error:', error);
    throw error;
  }
}

/** Upload both a CSV file and multiple resumes simultaneously */
export async function uploadCombined(csvFile: File | null, resumeFiles: File[], outputConfig?: string): Promise<BatchProcessingResponse> {
  const formData = new FormData();
  if (csvFile) {
    formData.append('file', csvFile);
  }
  for (const file of resumeFiles) {
    formData.append('resumes', file);
  }
  if (outputConfig) {
    formData.append('output_config', outputConfig);
  }
  try {
    return await postFormData(`${API_BASE_URL}/upload-combined`, formData);
  } catch (error: any) {
    console.error('API uploadCombined error:', error);
    throw error;
  }
}

