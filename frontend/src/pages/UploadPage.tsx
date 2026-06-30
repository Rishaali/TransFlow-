import React, { useState, useRef, useCallback } from 'react';
import {
  FileSpreadsheet, AlertCircle, RefreshCw, Layers,
  FileText, FolderOpen, CheckCircle, X, File as FileIcon, ChevronRight
} from 'lucide-react';
import { uploadCSV, uploadResume, uploadResumeFolder, uploadCombined } from '../services/api';
import type { BatchProcessingResponse } from '../services/api';

interface UploadPageProps {
  onSuccess: (data: BatchProcessingResponse) => void;
}

type UploadMode = 'csv' | 'resume' | 'multi_resume' | 'combined';

const PIPELINE_STEPS: Record<UploadMode, string[]> = {
  csv: [
    'Ingesting recruiter CSV export...',
    'Running format validation...',
    'Cleaning and standardizing fields...',
    'Resolving degree and job title aliases...',
    'Calculating deterministic confidence scores...',
    'Generating explainability maps...',
    'Sorting profiles by confidence...',
  ],
  resume: [
    'Extracting text from resume...',
    'Detecting candidate name & headline...',
    'Parsing emails, phones & links...',
    'Extracting skills with canonical matching...',
    'Parsing experience & education sections...',
    'Normalizing dates to YYYY-MM format...',
    'Computing confidence score...',
  ],

  multi_resume: [
    'Reading uploaded resumes...',
    'Running text extraction engine...',
    'Parsing individual profiles...',
    'Normalizing fields & values...',
    'Computing candidate scores...',
    'Sorting candidates by score descending...',
  ],
  combined: [
    'Ingesting CSV data & loading resumes...',
    'Extracting resume text content...',
    'Normalizing fields across all inputs...',
    'Intelligently merging duplicate profiles...',
    'Generating confidence scores & explanations...',
    'Applying schema projection configuration...',
    'Sorting combined candidates by score...',
  ],
};

export const UploadPage: React.FC<UploadPageProps> = ({ onSuccess }) => {
  const [mode, setMode] = useState<UploadMode>('csv');
  const [file, setFile] = useState<File | null>(null);
  const [folderFiles, setFolderFiles] = useState<File[]>([]);
  const [dragActive, setDragActive] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [processingStep, setProcessingStep] = useState('');



  const csvInputRef = useRef<HTMLInputElement>(null);
  const resumeInputRef = useRef<HTMLInputElement>(null);

  const multiResumeInputRef = useRef<HTMLInputElement>(null);

  const resetFiles = () => {
    setFile(null);
    setFolderFiles([]);
    setError(null);
  };

  const handleModeChange = (newMode: UploadMode) => {
    setMode(newMode);
    resetFiles();
  };

  const isValidCSV = (f: File) => f.name.toLowerCase().endsWith('.csv');
  const isValidResume = (f: File) => /\.(pdf|docx|doc)$/i.test(f.name);


  // ─── Drag & Drop ──────────────────────────────────────────────────────────────
  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault(); e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') setDragActive(true);
    else if (e.type === 'dragleave') setDragActive(false);
  };

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault(); e.stopPropagation();
    setDragActive(false);
    const dropped = Array.from(e.dataTransfer.files);
    if (!dropped.length) return;

    if (mode === 'csv') {
      const csv = dropped.find(isValidCSV);
      if (csv) { setFile(csv); setError(null); }
      else setError('Please drop a CSV file (.csv).');
    } else if (mode === 'resume') {
      const res = dropped.find(isValidResume);
      if (res) { setFile(res); setError(null); }
      else setError('Please drop a PDF or DOCX resume file.');
    } else if (mode === 'combined') {
      const csv = dropped.find(isValidCSV);
      const resumes = dropped.filter(isValidResume);
      if (csv) { setFile(csv); }
      if (resumes.length) {
        setFolderFiles(prev => {
          const names = new Set(prev.map(f => f.name));
          return [...prev, ...resumes.filter(r => !names.has(r.name))];
        });
      }
      setError(null);
    } else {
      const resumes = dropped.filter(isValidResume);
      if (resumes.length) {
        setFolderFiles(prev => {
          const names = new Set(prev.map(f => f.name));
          return [...prev, ...resumes.filter(r => !names.has(r.name))];
        });
        setError(null);
      } else setError('Please drop PDF or DOCX resume files.');
    }
  }, [mode]);

  const handleCSVDrop = (e: React.DragEvent) => {
    e.preventDefault(); e.stopPropagation();
    setDragActive(false);
    const dropped = Array.from(e.dataTransfer.files);
    const csv = dropped.find(isValidCSV);
    if (csv) { setFile(csv); setError(null); }
    else setError('Please drop a CSV file (.csv).');
  };

  const handleResumesDrop = (e: React.DragEvent) => {
    e.preventDefault(); e.stopPropagation();
    setDragActive(false);
    const dropped = Array.from(e.dataTransfer.files);
    const resumes = dropped.filter(isValidResume);
    if (resumes.length) {
      setFolderFiles(prev => {
        const names = new Set(prev.map(f => f.name));
        return [...prev, ...resumes.filter(r => !names.has(r.name))];
      });
      setError(null);
    } else setError('Please drop PDF or DOCX resume files.');
  };

  // ─── File Input Handlers ──────────────────────────────────────────────────────
  const handleCSVChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (f && isValidCSV(f)) { setFile(f); setError(null); }
  };
  const handleResumeChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (f && isValidResume(f)) { setFile(f); setError(null); }
  };
  const handleFolderChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []).filter(isValidResume);
    if (files.length) {
      setFolderFiles(prev => {
        const names = new Set(prev.map(f => f.name));
        return [...prev, ...files.filter(f => !names.has(f.name))];
      });
      setError(null);
    }
  };
  const removeFile = (idx: number) => {
    setFolderFiles(prev => prev.filter((_, i) => i !== idx));
  };

  // ─── Submit ───────────────────────────────────────────────────────────────────
  const handleSubmit = async () => {
    const isMultiUpload = mode === 'multi_resume';
    if (mode === 'combined') {
      if (!file && !folderFiles.length) {
        setError('Please upload a CSV file, at least one resume, or both.');
        return;
      }
    } else {
      if (!isMultiUpload && !file) return;
      if (isMultiUpload && !folderFiles.length) return;
    }

    setLoading(true);
    setError(null);

    const steps = PIPELINE_STEPS[mode];
    let stepIdx = 0;
    setProcessingStep(steps[0]);
    const interval = setInterval(() => {
      if (stepIdx < steps.length - 1) setProcessingStep(steps[++stepIdx]);
    }, 650);

    const configStr = undefined;

    try {
      let result: BatchProcessingResponse;
      if (mode === 'csv') {
        result = await uploadCSV(file!, configStr);
      } else if (mode === 'resume') {
        result = await uploadResume(file!, configStr);
      } else if (mode === 'combined') {
        result = await uploadCombined(file, folderFiles, configStr);
      } else {
        result = await uploadResumeFolder(folderFiles, configStr);
      }
      clearInterval(interval);
      setProcessingStep('✓ Complete!');
      setTimeout(() => onSuccess(result), 400);
    } catch (err: any) {
      clearInterval(interval);
      setError(err.message || 'An error occurred during processing.');
      setLoading(false);
    }
  };

  const canSubmit = mode === 'combined'
    ? (!!file || folderFiles.length > 0)
    : mode === 'multi_resume' ? folderFiles.length > 0 : !!file;

  // ─── Tab Config ───────────────────────────────────────────────────────────────
  const tabs: { key: UploadMode; label: string; icon: React.ReactNode; desc: string; color: string }[] = [
    {
      key: 'csv',
      label: 'CSV Export',
      icon: <FileSpreadsheet className="w-5 h-5" />,
      desc: 'Recruiter spreadsheet',
      color: 'indigo',
    },
    {
      key: 'resume',
      label: 'Single Resume',
      icon: <FileText className="w-5 h-5" />,
      desc: 'PDF or DOCX file',
      color: 'sky',
    },
    {
      key: 'combined',
      label: 'Combined Upload',
      icon: <Layers className="w-5 h-5" />,
      desc: 'CSV + Resumes',
      color: 'indigo',
    },
    {
      key: 'multi_resume',
      label: 'Multi-Resume',
      icon: <FolderOpen className="w-5 h-5" />,
      desc: 'Upload multi resumes',
      color: 'violet',
    },
  ];

  const activeColor = tabs.find(t => t.key === mode)?.color || 'violet';

  return (
    <div className="flex flex-col items-center justify-center min-h-[80vh] px-4">
      {/* Hero */}
      <div className="w-full max-w-2xl text-center mb-10">
        <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full border border-indigo-500/20 bg-indigo-500/5 text-indigo-400 text-xs font-bold mb-4 tracking-widest uppercase">
          <Layers className="w-3.5 h-3.5" /> Extract · Clean · Normalize · Merge
        </div>
        <h1 className="text-4xl md:text-5xl font-extrabold tracking-tight bg-gradient-to-r from-white via-slate-100 to-slate-400 bg-clip-text text-transparent leading-tight">
          Candidate Profile Generator
        </h1>
        <p className="mt-3 text-slate-400 text-base md:text-lg max-w-xl mx-auto">
          Upload a CSV export or resume files. We extract, clean, normalize and merge profiles into the canonical schema — sorted by confidence.
        </p>
      </div>

      {/* Mode Tabs */}
      <div className="w-full max-w-2xl mb-5">
        <div className="grid grid-cols-4 gap-2 p-1.5 rounded-2xl bg-[#0d1327]/80 border border-[#1e2d50]/80 backdrop-blur-sm">
          {tabs.map((tab) => (
            <button
              key={tab.key}
              onClick={() => handleModeChange(tab.key)}
              disabled={loading}
              className={`relative flex flex-col items-center gap-1.5 py-3 px-2 rounded-xl font-semibold text-xs transition-all duration-200 ${
                mode === tab.key
                  ? `bg-${tab.color}-500/15 text-${tab.color}-400 border border-${tab.color}-500/30 shadow-lg`
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/50'
              }`}
            >
              <span className={mode === tab.key ? `text-${tab.color}-400` : 'text-slate-500'}>
                {tab.icon}
              </span>
              <span className="font-bold">{tab.label}</span>
              <span className="text-[10px] font-normal opacity-60 text-center">{tab.desc}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Upload Card */}
      <div className="w-full max-w-2xl glass-panel p-8 relative overflow-hidden">
        {/* Glow accents */}
        <div className={`absolute top-0 right-0 -mt-10 -mr-10 w-40 h-40 bg-${activeColor}-500/10 rounded-full blur-3xl pointer-events-none`} />
        <div className={`absolute bottom-0 left-0 -mb-10 -ml-10 w-32 h-32 bg-${activeColor}-500/5 rounded-full blur-2xl pointer-events-none`} />

        {loading ? (
          /* ── Loading State ── */
          <div className="flex flex-col items-center justify-center py-14 space-y-4">
            <div className="relative flex items-center justify-center">
              <div className={`w-20 h-20 border-4 border-${activeColor}-500/20 border-t-${activeColor}-500 rounded-full animate-spin`} />
              <div className="absolute">
                {mode === 'csv'    ? <FileSpreadsheet className={`w-7 h-7 text-${activeColor}-400 animate-pulse`} /> :
                 mode === 'resume' ? <FileText         className={`w-7 h-7 text-${activeColor}-400 animate-pulse`} /> :
                                    <FolderOpen       className={`w-7 h-7 text-${activeColor}-400 animate-pulse`} />}
              </div>
            </div>
            <div className="text-center">
              <h3 className="text-lg font-bold text-slate-100">Processing Candidate Data</h3>
              <p className={`text-sm font-mono text-${activeColor}-400 animate-pulse mt-1.5 h-5`}>
                {processingStep}
              </p>
            </div>
            <div className="w-56 bg-slate-800 h-1.5 rounded-full overflow-hidden border border-slate-700/50">
              <div className={`bg-${activeColor}-500 h-full rounded-full`} style={{ animation: 'loading 1.4s infinite linear', width: '45%' }} />
            </div>
            <style>{`@keyframes loading { 0%{transform:translateX(-120%)} 100%{transform:translateX(280%)} }`}</style>
          </div>
        ) : (
          <div className="space-y-5">
            {/* ── CSV Mode ── */}
            {mode === 'csv' && (
              <>
                <input ref={csvInputRef} type="file" className="opacity-0 absolute pointer-events-none w-0 h-0" accept=".csv" onChange={handleCSVChange} />
                <DropZone
                  dragActive={dragActive}
                  onDrag={handleDrag}
                  onDrop={handleDrop}
                  onClick={() => csvInputRef.current?.click()}
                  icon={<FileSpreadsheet className="w-9 h-9" />}
                  color="indigo"
                  file={file}
                  emptyTitle="Drag & drop your CSV file"
                  emptySubtitle="or click to browse local files"
                  hint="Supports recruiter CSV exports"
                  onClear={() => { setFile(null); setError(null); }}
                />
                <FormatNote items={['Comma / semicolon delimiters', 'Any column header naming', 'UTF-8, Latin-1, CP1252 encoding']} />
              </>
            )}

            {/* ── Single Resume Mode ── */}
            {mode === 'resume' && (
              <>
                <input ref={resumeInputRef} type="file" className="opacity-0 absolute pointer-events-none w-0 h-0" accept=".pdf,.docx,.doc" onChange={handleResumeChange} />
                <DropZone
                  dragActive={dragActive}
                  onDrag={handleDrag}
                  onDrop={handleDrop}
                  onClick={() => resumeInputRef.current?.click()}
                  icon={<FileText className="w-9 h-9" />}
                  color="sky"
                  file={file}
                  emptyTitle="Drag & drop a resume file"
                  emptySubtitle="or click to browse — PDF or DOCX"
                  hint="Supports .pdf · .docx · .doc"
                  onClear={() => { setFile(null); setError(null); }}
                />
                <FormatNote items={['Text-based PDF or DOCX', 'Extracts name, skills, experience', 'Auto-detects sections']} />
              </>
            )}

            {/* ── Multi-Resume Mode ── */}
            {mode === 'multi_resume' && (
              <>
                <input ref={multiResumeInputRef} type="file" className="opacity-0 absolute pointer-events-none w-0 h-0" accept=".pdf,.docx,.doc" onChange={handleFolderChange} multiple />
                <div
                  onDragEnter={handleDrag} onDragOver={handleDrag}
                  onDragLeave={handleDrag} onDrop={handleDrop}
                  onClick={() => multiResumeInputRef.current?.click()}
                  className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all duration-300 ${
                    dragActive
                      ? 'border-violet-500 bg-violet-500/5 shadow-inner'
                      : 'border-[#1e2d50] hover:border-slate-700 bg-[#0d1327]/20'
                  }`}
                >
                  <FolderOpen className="w-10 h-10 text-violet-400/60 mx-auto mb-3" />
                  <p className="text-slate-300 font-semibold">Drag & drop multiple resume files here</p>
                  <p className="text-sm text-slate-500 mt-1">or click to browse local files — PDF or DOCX</p>
                  <div className="flex justify-center gap-3 mt-4" onClick={e => e.stopPropagation()}>
                    <button
                      type="button"
                      id="load-demo-resumes-btn"
                      onClick={async (e) => {
                        e.stopPropagation();
                        try {
                          setError(null);
                          const r1 = await fetch('/John_Doe_Resume.docx');
                          const b1 = await r1.blob();
                          const f1 = new File([b1], 'John_Doe_Resume.docx', { type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' });

                          const r2 = await fetch('/Jane_Smith_Resume.docx');
                          const b2 = await r2.blob();
                          const f2 = new File([b2], 'Jane_Smith_Resume.docx', { type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' });

                          setFolderFiles([f1, f2]);
                        } catch (err: any) {
                          setError("Failed to load demo files: " + err.message);
                        }
                      }}
                      className="px-4 py-2 rounded-xl bg-violet-500/10 border border-violet-500/20 text-violet-400 text-xs font-bold hover:bg-violet-500/20 transition-all flex items-center gap-1.5"
                    >
                      <Layers className="w-3.5 h-3.5" /> Load Demo Resumes
                    </button>
                  </div>
                  <p className="text-[10px] text-slate-600 uppercase tracking-widest mt-3">Select multiple files at once</p>
                </div>

                {/* File list */}
                {folderFiles.length > 0 && (
                  <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
                    <div className="flex items-center justify-between mb-1">
                      <p className="text-xs font-bold text-slate-400 uppercase tracking-wider">
                        {folderFiles.length} file{folderFiles.length !== 1 ? 's' : ''} selected
                      </p>
                      <button onClick={() => setFolderFiles([])} className="text-xs text-rose-400 hover:text-rose-300 font-semibold">
                        Clear all
                      </button>
                    </div>
                    {folderFiles.map((f, i) => (
                      <div key={i} className="flex items-center gap-3 p-2.5 rounded-lg bg-slate-900/50 border border-[#1e2d50] group">
                        <FileIcon className="w-4 h-4 text-violet-400 shrink-0" />
                        <span className="text-xs text-slate-300 font-mono truncate flex-1">{f.name}</span>
                        <span className="text-[10px] text-slate-500 font-mono shrink-0">
                          {(f.size / 1024).toFixed(0)} KB
                        </span>
                        <button onClick={() => removeFile(i)} className="text-slate-600 hover:text-rose-400 transition-colors opacity-0 group-hover:opacity-100">
                          <X className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
                <FormatNote items={['Processed in parallel', 'Duplicate candidates merged', 'Sorted by confidence score']} />
              </>
            )}

            {/* ── Combined CSV + Multi-Resume Mode ── */}
            {mode === 'combined' && (
              <div className="space-y-6">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {/* Left Column: CSV */}
                  <div className="space-y-2">
                    <span className="text-xs font-bold text-slate-400 uppercase tracking-wider block text-left">1. CSV Export</span>
                    <input ref={csvInputRef} type="file" className="opacity-0 absolute pointer-events-none w-0 h-0" accept=".csv" onChange={handleCSVChange} />
                    <div
                      onDragEnter={handleDrag} onDragOver={handleDrag}
                      onDragLeave={handleDrag} onDrop={handleCSVDrop}
                      onClick={() => csvInputRef.current?.click()}
                      className={`border-2 border-dashed rounded-xl p-6 text-center cursor-pointer transition-all duration-300 ${
                        file
                          ? 'border-indigo-500 bg-indigo-500/5'
                          : dragActive
                          ? 'border-indigo-500 bg-indigo-500/5 shadow-inner'
                          : 'border-[#1e2d50] hover:border-slate-700 bg-[#0d1327]/20'
                      }`}
                    >
                      <FileSpreadsheet className="w-8 h-8 text-indigo-400/60 mx-auto mb-2" />
                      {file ? (
                        <div>
                          <p className="text-slate-200 text-sm font-semibold truncate max-w-xs mx-auto">{file.name}</p>
                          <p className="text-[11px] text-slate-500 mt-1">{(file.size / 1024).toFixed(1)} KB</p>
                        </div>
                      ) : (
                        <div>
                          <p className="text-slate-355 text-xs font-semibold">Drop CSV file here</p>
                          <p className="text-[10px] text-slate-500 mt-0.5">or click to browse</p>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Right Column: Resumes */}
                  <div className="space-y-2">
                    <span className="text-xs font-bold text-slate-400 uppercase tracking-wider block text-left">2. Candidate Resumes</span>
                    <input ref={multiResumeInputRef} type="file" className="opacity-0 absolute pointer-events-none w-0 h-0" accept=".pdf,.docx,.doc" onChange={handleFolderChange} multiple />
                    <div
                      onDragEnter={handleDrag} onDragOver={handleDrag}
                      onDragLeave={handleDrag} onDrop={handleResumesDrop}
                      onClick={() => multiResumeInputRef.current?.click()}
                      className={`border-2 border-dashed rounded-xl p-6 text-center cursor-pointer transition-all duration-300 ${
                        folderFiles.length > 0
                          ? 'border-violet-500 bg-violet-500/5'
                          : dragActive
                          ? 'border-violet-500 bg-violet-500/5 shadow-inner'
                          : 'border-[#1e2d50] hover:border-slate-700 bg-[#0d1327]/20'
                      }`}
                    >
                      <FolderOpen className="w-8 h-8 text-violet-400/60 mx-auto mb-2" />
                      {folderFiles.length > 0 ? (
                        <div>
                          <p className="text-slate-200 text-sm font-semibold truncate">{folderFiles.length} resume(s) selected</p>
                          <p className="text-[11px] text-slate-550 mt-1">Ready to merge</p>
                        </div>
                      ) : (
                        <div>
                          <p className="text-slate-355 text-xs font-semibold">Drop resumes here</p>
                          <p className="text-[10px] text-slate-500 mt-0.5">or click to browse multiple</p>
                        </div>
                      )}
                    </div>
                  </div>
                </div>

                {/* Combined Demo Button */}
                <div className="flex flex-wrap items-center justify-between gap-4 p-4 rounded-xl border border-[#1e2d50] bg-[#0d1327]/40 text-left">
                  <div className="text-left">
                    <p className="text-xs font-semibold text-slate-300">Quick Test Drive</p>
                    <p className="text-[10px] text-slate-500 mt-0.5">Loads demo recruiter CSV export along with two parsed DOCX resumes to demonstrate profile merging.</p>
                  </div>
                  <button
                    type="button"
                    id="load-combined-demo-btn"
                    onClick={async (e) => {
                      e.stopPropagation();
                      try {
                        setError(null);
                        // Fetch sample CSV export
                        const csvRes = await fetch('/sample_recruiter_export.csv');
                        const csvBlob = await csvRes.blob();
                        const csvFile = new File([csvBlob], 'sample_recruiter_export.csv', { type: 'text/csv' });
                        setFile(csvFile);

                        // Fetch mock resumes
                        const r1 = await fetch('/John_Doe_Resume.docx');
                        const b1 = await r1.blob();
                        const f1 = new File([b1], 'John_Doe_Resume.docx', { type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' });

                        const r2 = await fetch('/Jane_Smith_Resume.docx');
                        const b2 = await r2.blob();
                        const f2 = new File([b2], 'Jane_Smith_Resume.docx', { type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' });

                        setFolderFiles([f1, f2]);
                      } catch (err: any) {
                        setError("Failed to load combined demo files: " + err.message);
                      }
                    }}
                    className="px-3.5 py-1.5 rounded-lg bg-indigo-500/10 border border-indigo-500/20 text-indigo-400 text-xs font-bold hover:bg-indigo-500/20 transition-all flex items-center gap-1.5 cursor-pointer"
                  >
                    <Layers className="w-3.5 h-3.5" /> Load Combined Demo
                  </button>
                </div>

                {/* Display Lists of files */}
                {(file || folderFiles.length > 0) && (
                  <div className="space-y-3 p-4 rounded-xl border border-[#1e2d50] bg-[#070b18]/25 max-h-48 overflow-y-auto">
                    {file && (
                      <div className="flex items-center justify-between border-b border-[#1e2d50] pb-2">
                        <span className="text-xs font-bold text-indigo-400 uppercase tracking-wider">CSV Spreadsheet</span>
                        <div className="flex items-center gap-2">
                          <span className="text-xs text-slate-300 truncate max-w-xs">{file.name}</span>
                          <button onClick={() => setFile(null)} className="p-1 hover:bg-slate-800 rounded-lg text-slate-500 hover:text-slate-350 transition-colors">
                            <X className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>
                    )}
                    {folderFiles.length > 0 && (
                      <div className="space-y-1.5 pt-1 text-left">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-bold text-violet-400 uppercase tracking-wider">Resumes ({folderFiles.length})</span>
                          <button onClick={() => setFolderFiles([])} className="text-[10px] text-rose-400 hover:text-rose-300 font-semibold">Clear all</button>
                        </div>
                        {folderFiles.map((f, i) => (
                          <div key={i} className="flex items-center justify-between text-xs text-slate-400 pl-2">
                            <span className="truncate max-w-xs">{f.name}</span>
                            <div className="flex items-center gap-2">
                              <span>{(f.size / 1024).toFixed(1)} KB</span>
                              <button onClick={() => removeFile(i)} className="p-0.5 hover:bg-slate-800 rounded text-slate-500 hover:text-rose-400">
                                <X className="w-3 h-3" />
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
                <FormatNote items={['Combines CSV row records and PDF/DOCX resumes', 'Intelligently merges duplicate profiles', 'Cross-source E.164 phone and email normalization']} />
              </div>
            )}


            {/* Error */}
            {error && (
              <div className="flex items-start gap-3 p-4 rounded-xl border border-rose-500/20 bg-rose-500/5 text-rose-400 text-sm">
                <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
                <div>
                  <h4 className="font-semibold">Processing Failed</h4>
                  <p className="mt-0.5 text-xs text-rose-300/80">{error}</p>
                </div>
              </div>
            )}

            {/* Submit Button */}
            <button
              onClick={handleSubmit}
              disabled={!canSubmit}
              className={`w-full py-3.5 px-4 rounded-xl font-bold flex items-center justify-center gap-2.5 transition-all duration-300 shadow-lg text-sm ${
                canSubmit
                  ? `bg-${activeColor}-500 hover:bg-${activeColor}-400 text-slate-950 shadow-${activeColor}-500/20 active:scale-[0.98]`
                  : 'bg-slate-800 text-slate-500 cursor-not-allowed shadow-none'
              }`}
            >
              <RefreshCw className={`w-4 h-4 ${!canSubmit ? 'text-slate-600' : ''}`} />
              {mode === 'csv'    ? 'Extract & Normalize CSV'    :
               mode === 'resume' ? 'Extract & Normalize Resume'  :
                                   `Process ${folderFiles.length || ''} Resume${folderFiles.length !== 1 ? 's' : ''}`}
              {canSubmit && <ChevronRight className="w-4 h-4" />}
            </button>
          </div>
        )}
      </div>


    </div>
  );
};

// ─── Sub-Components ───────────────────────────────────────────────────────────

function DropZone({
  dragActive, onDrag, onDrop, onClick, icon, color, file, emptyTitle, emptySubtitle, hint, onClear
}: {
  dragActive: boolean;
  onDrag: (e: React.DragEvent) => void;
  onDrop: (e: React.DragEvent) => void;
  onClick: () => void;
  icon: React.ReactNode;
  color: string;
  file: File | null;
  emptyTitle: string;
  emptySubtitle: string;
  hint: string;
  onClear: () => void;
}) {
  return (
    <div
      onDragEnter={onDrag} onDragOver={onDrag} onDragLeave={onDrag} onDrop={onDrop}
      onClick={onClick}
      className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all duration-300 ${
        dragActive
          ? `border-${color}-500 bg-${color}-500/5 shadow-inner`
          : 'border-[#1e2d50] hover:border-slate-700 bg-[#0d1327]/20'
      }`}
    >
      <div className="flex flex-col items-center justify-center gap-3">
        <div className={`p-4 rounded-2xl transition-colors duration-300 ${
          file ? `bg-${color}-500/10 text-${color}-400` : 'bg-[#070b18] text-slate-500'
        }`}>
          {icon}
        </div>

        {file ? (
          <div className="space-y-1" onClick={e => e.stopPropagation()}>
            <div className="flex items-center gap-2 justify-center">
              <CheckCircle className={`w-4 h-4 text-${color}-400`} />
              <p className="text-slate-100 font-bold text-sm">{file.name}</p>
              <button
                onClick={onClear}
                className="text-slate-500 hover:text-rose-400 transition-colors ml-1"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
            <p className="text-xs text-slate-500 font-mono">
              {(file.size / 1024).toFixed(2)} KB
            </p>
          </div>
        ) : (
          <div className="space-y-1">
            <p className="text-slate-200 font-semibold">{emptyTitle}</p>
            <p className="text-sm text-slate-500">{emptySubtitle}</p>
          </div>
        )}

        <p className="text-[11px] text-slate-600 uppercase tracking-widest">{hint}</p>
      </div>
    </div>
  );
}

function FormatNote({ items }: { items: string[] }) {
  return (
    <div className="flex flex-wrap gap-2">
      {items.map((item, i) => (
        <span key={i} className="text-[11px] font-mono text-slate-500 px-2.5 py-1 rounded-lg bg-[#0d1327]/40 border border-[#1e2d50]/60">
          ✓ {item}
        </span>
      ))}
    </div>
  );
}
