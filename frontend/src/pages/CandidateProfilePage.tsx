import React, { useState, useEffect } from 'react';
import {
  Download, ChevronDown, ChevronUp, User, Mail, Phone, MapPin,
  Globe, Briefcase, GraduationCap, CheckCircle2, AlertTriangle,
  Clock, ShieldAlert, Sparkles, Award, MessageSquare, Search,
  Link2, Code2, FileText, Database,
  TrendingUp, Calendar, BookOpen, Layers
} from 'lucide-react';
import type { BatchProcessingResponse, SkillItem } from '../services/api';

interface CandidateProfilePageProps {
  data: BatchProcessingResponse;
  onReset: () => void;
}

// ─── Helpers ────────────────────────────────────────────────────────────────────

const getConfidenceColor = (score: number) => {
  if (score >= 85) return { text: 'text-indigo-400', bg: 'bg-indigo-500', border: 'border-indigo-500/30', light: 'bg-indigo-500/10' };
  if (score >= 60) return { text: 'text-amber-400',   bg: 'bg-amber-500',   border: 'border-amber-500/30',   light: 'bg-amber-500/10'   };
  return              { text: 'text-rose-400',     bg: 'bg-rose-500',     border: 'border-rose-500/30',     light: 'bg-rose-500/10'    };
};

const ConfidenceBadge = ({ score }: { score: number }) => {
  const c = getConfidenceColor(score);
  return (
    <span className={`text-xs font-bold font-mono px-2 py-0.5 rounded border ${c.border} ${c.text} ${c.light}`}>
      {score.toFixed(1)}%
    </span>
  );
};

const ProgressBar = ({ value, color = 'indigo' }: { value: number; color?: string }) => (
  <div className="w-full bg-slate-900 h-1.5 rounded-full overflow-hidden border border-[#1e2d50]/60">
    <div
      className={`bg-${color}-500 h-full rounded-full transition-all duration-700 ease-out`}
      style={{ width: `${Math.min(100, Math.max(0, value))}%` }}
    />
  </div>
);

export const CandidateProfilePage: React.FC<CandidateProfilePageProps> = ({ data, onReset }) => {
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [searchTerm, setSearchTerm] = useState('');
  const [openAccordion, setOpenAccordion] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'profile' | 'provenance' | 'report' | 'projected'>('profile');
  const [sortBy, setSortBy] = useState<'score_desc' | 'score_asc' | 'experience' | 'name'>('score_desc');

  // Filter States
  const [minExperience, setMinExperience] = useState<number>(0);
  const [minScore, setMinScore] = useState<number>(0);
  const [requiredSkills, setRequiredSkills] = useState<string>('');
  const [filterLocation, setFilterLocation] = useState<string>('');
  const [showFilters, setShowFilters] = useState<boolean>(false);

  const { candidates, errors, processing_time_ms, statistics, total_records } = data;
  const cand = candidates[selectedIdx] || null;

  const filtered = candidates
    .map((c, idx) => ({ c, idx }))
    .filter(({ c }) => {
      // 1. Search term match
      const q = searchTerm.toLowerCase();
      const matchesSearch = !q || (
        c.full_name?.toLowerCase().includes(q) ||
        c.emails?.[0]?.toLowerCase().includes(q) ||
        c.headline?.toLowerCase().includes(q)
      );
      if (!matchesSearch) return false;

      // 2. Minimum Experience match
      if (minExperience > 0 && (c.years_experience || 0) < minExperience) {
        return false;
      }

      // 3. Minimum Confidence Score match
      if (minScore > 0 && c.overall_confidence < minScore) {
        return false;
      }

      // 4. Required Skills match
      if (requiredSkills.trim()) {
        const reqSkillsList = requiredSkills.toLowerCase().split(',').map(s => s.trim()).filter(Boolean);
        const candSkills = (Array.isArray(c.skills) ? c.skills : []).map(s => s.name.toLowerCase());
        const hasAllSkills = reqSkillsList.every(reqSkill => 
          candSkills.some(cs => cs.includes(reqSkill))
        );
        if (!hasAllSkills) return false;
      }

      // 5. Location match
      if (filterLocation.trim()) {
        const locQ = filterLocation.toLowerCase().trim();
        const city = c.location?.city?.toLowerCase() || '';
        const region = c.location?.region?.toLowerCase() || '';
        const country = c.location?.country?.toLowerCase() || '';
        if (!city.includes(locQ) && !region.includes(locQ) && !country.includes(locQ)) {
          return false;
        }
      }

      return true;
    });

  const sortedAndFiltered = [...filtered].sort((a, b) => {
    if (sortBy === 'score_desc') {
      return b.c.overall_confidence - a.c.overall_confidence;
    }
    if (sortBy === 'score_asc') {
      return a.c.overall_confidence - b.c.overall_confidence;
    }
    if (sortBy === 'experience') {
      return (b.c.years_experience || 0) - (a.c.years_experience || 0);
    }
    if (sortBy === 'name') {
      return (a.c.full_name || '').localeCompare(b.c.full_name || '');
    }
    return 0;
  });

  // Keep selection valid when filters change
  useEffect(() => {
    if (sortedAndFiltered.length > 0) {
      const isStillVisible = sortedAndFiltered.some(({ idx }) => idx === selectedIdx);
      if (!isStillVisible) {
        setSelectedIdx(sortedAndFiltered[0].idx);
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchTerm, minExperience, minScore, requiredSkills, filterLocation, sortBy, sortedAndFiltered.length]);

  const handleDownloadSingle = () => {
    if (!cand) return;
    const blob = new Blob([JSON.stringify(cand, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${cand.full_name?.toLowerCase().replace(/\s+/g, '_') || cand.candidate_id}_profile.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDownloadPDF = () => {
    // Directly download the technical design PDF from backend endpoint
    const url = `${process.env.REACT_APP_API_BASE_URL || ''}/api/download/technical-design`;
    const a = document.createElement('a');
    a.href = url;
    a.download = 'TransFlow_TechnicalDesign_Eightfold.pdf';
    a.click();
  };

  const handleDownloadBatch = () => {
    const blob = new Blob([JSON.stringify(candidates, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'candidate_profiles_batch.json';
    a.click();
    URL.revokeObjectURL(url);
  };

  const getStatusClass = (status: string) => ({
    VALID:     'bg-indigo-500/10 text-indigo-400 border-indigo-500/20',
    CORRECTED: 'bg-blue-500/10 text-blue-400 border-blue-500/20',
    INFERRED:  'bg-amber-500/10 text-amber-400 border-amber-500/20',
    INVALID:   'bg-rose-500/10 text-rose-400 border-rose-500/20',
    MISSING:   'bg-slate-800 text-slate-400 border-slate-700',
  }[status] || 'bg-slate-800 text-slate-400 border-slate-700');

  return (
    <div className="max-w-7xl mx-auto px-4 py-8">

      {/* ── Page Header ── */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-8">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight text-white flex items-center gap-2.5">
            <CheckCircle2 className="w-8 h-8 text-indigo-400" />
            Pipeline Processing Dashboard
          </h1>
          <p className="text-slate-400 mt-1 text-sm">
            {candidates.length} canonical profiles extracted · sorted by confidence ↓
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button onClick={onReset} className="px-4 py-2 border border-[#1e2d50] hover:border-slate-700 bg-slate-900/50 hover:bg-slate-900 rounded-xl text-slate-300 text-sm font-semibold transition-all">
            ← Upload New File
          </button>
          <button onClick={handleDownloadBatch} className="px-4 py-2 bg-slate-800 hover:bg-slate-700 border border-slate-700 text-white rounded-xl text-sm font-semibold flex items-center gap-1.5 transition-all">
            <Download className="w-4 h-4" /> Batch JSON
          </button>
        </div>
      </div>

      {/* ── Stats Cards ── */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3 mb-8">
        {[
          { icon: <Clock className="w-5 h-5" />, label: 'Processing', value: `${processing_time_ms} ms`, color: 'text-indigo-400' },
          { icon: <User className="w-5 h-5" />, label: 'Processed', value: `${candidates.length} / ${total_records}`, color: 'text-slate-300' },
          { icon: <Sparkles className="w-5 h-5" />, label: 'Avg Confidence', value: `${statistics.average_confidence}%`, color: 'text-indigo-400' },
          { icon: <AlertTriangle className="w-5 h-5" />, label: 'Fields Normalized', value: `${statistics.fields_normalized + statistics.fields_corrected}`, color: 'text-amber-400' },
          { icon: <ShieldAlert className="w-5 h-5" />, label: 'Errors', value: `${errors.length}`, color: errors.length > 0 ? 'text-rose-400' : 'text-slate-400' },
        ].map((card, i) => (
          <div key={i} className={`glass-panel p-4 flex items-center gap-3 ${i === 4 ? 'col-span-2 lg:col-span-1' : ''}`}>
            <div className={`p-3 rounded-xl bg-slate-800/80 border border-slate-700/50 ${card.color}`}>
              {card.icon}
            </div>
            <div>
              <p className="text-[11px] text-slate-400 uppercase font-bold tracking-wider">{card.label}</p>
              <h4 className={`text-xl font-bold font-mono mt-0.5 ${card.color}`}>{card.value}</h4>
            </div>
          </div>
        ))}
      </div>

      {/* ── Tab Navigation ── */}
      <div className="flex border-b border-[#1e2d50] mb-6 gap-6">
        {[
          { key: 'profile' as const, label: `Candidate Profiles (${candidates.length})` },
          ...(data.projected_candidates ? [{ key: 'projected' as const, label: 'Projected Output' }] : []),
          { key: 'provenance' as const, label: 'Provenance & Schema' },
          { key: 'report' as const, label: `Validation Report ${errors.length > 0 ? `(${errors.length})` : ''}` },
        ].map(tab => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`pb-3 font-semibold text-sm transition-all border-b-2 ${
              activeTab === tab.key
                ? 'text-indigo-400 border-indigo-400'
                : 'text-slate-400 border-transparent hover:text-slate-300'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* ── Profile Tab ── */}
      {activeTab === 'profile' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">

          {/* Sidebar */}
          <div className="lg:col-span-4 glass-panel p-4 flex flex-col" style={{ maxHeight: '78vh' }}>
            <div className="flex items-center justify-between mb-3 shrink-0">
              <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">Sort Candidates</span>
              <select
                value={sortBy}
                onChange={e => setSortBy(e.target.value as any)}
                className="bg-[#070b18] border border-[#1e2d50] rounded-lg text-xs px-2.5 py-1 text-slate-300 focus:border-indigo-500/50 outline-none"
              >
                <option value="score_desc">Score: High to Low</option>
                <option value="score_asc">Score: Low to High</option>
                <option value="experience">Experience: High to Low</option>
                <option value="name">Name: A-Z</option>
              </select>
            </div>
            {/* Search and Filter Toggle */}
            <div className="flex gap-2 mb-3 shrink-0">
              <div className="relative flex-1">
                <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  placeholder="Search by name, headline..."
                  value={searchTerm}
                  onChange={e => setSearchTerm(e.target.value)}
                  className="w-full pl-9 pr-4 py-2 border border-[#1e2d50] bg-[#070b18] focus:border-indigo-500/50 rounded-xl text-sm placeholder-slate-500 outline-none text-slate-200 transition-colors"
                />
              </div>
              <button
                onClick={() => setShowFilters(!showFilters)}
                className={`px-3 py-2 border rounded-xl text-xs font-bold transition-all flex items-center gap-1.5 cursor-pointer ${
                  showFilters || minExperience > 0 || minScore > 0 || requiredSkills.trim() || filterLocation.trim()
                    ? 'border-indigo-500/40 bg-indigo-500/10 text-indigo-400'
                    : 'border-[#1e2d50] bg-[#070b18] text-slate-400 hover:text-slate-200'
                }`}
              >
                <Layers className="w-3.5 h-3.5" /> Filters
              </button>
            </div>

            {/* Collapsible Filters Card */}
            {showFilters && (
              <div className="p-3.5 border border-slate-850 bg-[#070b18]/40 rounded-xl mb-3 space-y-3 shrink-0 text-left animate-fadeIn">
                <div className="flex items-center justify-between border-b border-slate-850 pb-2">
                  <span className="text-xs font-bold text-slate-350">Filter Criteria</span>
                  <button
                    onClick={() => {
                      setMinExperience(0);
                      setMinScore(0);
                      setRequiredSkills('');
                      setFilterLocation('');
                    }}
                    className="text-[10px] text-slate-500 hover:text-rose-455 font-semibold transition-colors"
                  >
                    Reset All
                  </button>
                </div>
                
                {/* Min Experience */}
                <div className="space-y-1">
                  <div className="flex justify-between text-[10px] font-bold text-slate-450">
                    <span>Min Experience</span>
                    <span className="text-indigo-400">{minExperience} year{minExperience !== 1 ? 's' : ''}</span>
                  </div>
                  <input
                    type="range"
                    min="0"
                    max="15"
                    value={minExperience}
                    onChange={e => setMinExperience(parseInt(e.target.value))}
                    className="w-full accent-indigo-500 bg-slate-900 h-1 rounded-lg appearance-none cursor-pointer"
                  />
                </div>

                {/* Min Confidence Score */}
                <div className="space-y-1">
                  <div className="flex justify-between text-[10px] font-bold text-slate-450">
                    <span>Min Confidence Score</span>
                    <span className="text-indigo-400">{minScore}%</span>
                  </div>
                  <input
                    type="range"
                    min="0"
                    max="100"
                    value={minScore}
                    onChange={e => setMinScore(parseInt(e.target.value))}
                    className="w-full accent-indigo-500 bg-slate-900 h-1 rounded-lg appearance-none cursor-pointer"
                  />
                </div>

                {/* Required Skills */}
                <div className="space-y-1">
                  <label className="text-[10px] font-bold text-slate-455 block">Required Skills (comma separated)</label>
                  <input
                    type="text"
                    placeholder="e.g. Python, React, Docker"
                    value={requiredSkills}
                    onChange={e => setRequiredSkills(e.target.value)}
                    className="w-full px-2.5 py-1.5 border border-slate-850 bg-[#070b18] focus:border-indigo-500/50 rounded-lg text-xs outline-none text-slate-200 placeholder-slate-650"
                  />
                </div>

                {/* Location Search */}
                <div className="space-y-1">
                  <label className="text-[10px] font-bold text-slate-455 block">Location</label>
                  <input
                    type="text"
                    placeholder="e.g. California, San Francisco"
                    value={filterLocation}
                    onChange={e => setFilterLocation(e.target.value)}
                    className="w-full px-2.5 py-1.5 border border-slate-850 bg-[#070b18] focus:border-indigo-500/50 rounded-lg text-xs outline-none text-slate-200 placeholder-slate-650"
                  />
                </div>
              </div>
            )}
            <div className="overflow-y-auto space-y-1.5 pr-0.5 flex-1">
              {sortedAndFiltered.length === 0 ? (
                <div className="text-center py-8 text-sm text-slate-500">No candidates found.</div>
              ) : (
                sortedAndFiltered.map(({ c, idx }) => {
                  const cc = getConfidenceColor(c.overall_confidence);
                  return (
                    <button
                      key={idx}
                      onClick={() => { setSelectedIdx(idx); setOpenAccordion(null); }}
                      className={`w-full text-left p-3.5 rounded-xl border transition-all ${
                        selectedIdx === idx
                          ? 'border-indigo-500/30 bg-indigo-500/5'
                          : 'border-[#1e2d50]/80 bg-slate-900/10 hover:border-slate-700'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0 flex-1">
                          <h4 className="font-bold text-sm text-slate-100 truncate">{c.full_name || 'Unnamed Candidate'}</h4>
                          {c.headline && (
                            <p className="text-[11px] text-slate-400 truncate mt-0.5">{c.headline}</p>
                          )}
                          <p className="text-[11px] text-slate-500 font-mono truncate mt-0.5">{c.emails?.[0] || 'No email'}</p>
                        </div>
                        <div className={`shrink-0 text-xs font-bold font-mono px-2 py-0.5 rounded border ${cc.border} ${cc.text} ${cc.light}`}>
                          {c.overall_confidence.toFixed(1)}%
                        </div>
                      </div>
                      {/* Mini confidence bar */}
                      <div className="mt-2 w-full bg-slate-900 h-1 rounded-full overflow-hidden">
                        <div className={`${cc.bg} h-full rounded-full`} style={{ width: `${c.overall_confidence}%`, transition: 'width 0.6s ease' }} />
                      </div>
                      {c.metadata && (
                        <p className="text-[10px] text-slate-600 font-mono mt-1.5 capitalize">
                          {c.metadata.source_type?.replace('_', ' ')} · {Array.isArray(c.skills) ? c.skills.length : 0} skills
                        </p>
                      )}
                    </button>
                  );
                })
              )}
            </div>
          </div>

          {/* Main Panel */}
          <div className="lg:col-span-8 space-y-5">
            {!cand ? (
              <div className="glass-panel p-10 text-center text-slate-500">Select a candidate from the sidebar.</div>
            ) : (
              <>
                {/* ── Resume Card ── */}
                <div className="glass-panel p-7 relative overflow-hidden">
                  <div className="absolute top-0 right-0 -mt-12 -mr-12 w-48 h-48 bg-indigo-500/5 rounded-full blur-3xl pointer-events-none" />

                  {/* Actions */}
                  <div className="absolute top-5 right-5 flex gap-2">
                    <button onClick={handleDownloadSingle} className="p-2 border border-[#1e2d50] bg-[#0d1327]/60 hover:bg-slate-800 rounded-xl text-slate-300 hover:text-white transition-all flex items-center gap-1.5 text-xs font-semibold">
                      <Download className="w-3.5 h-3.5" /> JSON
                    </button>
                  </div>

                  {/* Name + Headline */}
                  <div className="space-y-3 border-b border-[#1e2d50] pb-5">
                    <div>
                      <h2 className="text-3xl font-extrabold text-white tracking-tight">
                        {cand.full_name || <span className="text-slate-600 italic">No Name</span>}
                      </h2>
                      {cand.headline && (
                        <p className="text-slate-300 font-medium mt-1">{cand.headline}</p>
                      )}
                      <div className="flex flex-wrap gap-x-4 gap-y-1.5 mt-3 text-sm text-slate-400">
                        {cand.emails?.[0] && (
                          <span className="flex items-center gap-1.5"><Mail className="w-4 h-4 text-indigo-400/80" /> {cand.emails[0]}</span>
                        )}
                        {cand.phones?.[0] && (
                          <span className="flex items-center gap-1.5"><Phone className="w-4 h-4 text-indigo-400/80" /> {cand.phones[0]}</span>
                        )}
                        {(cand.location?.city || cand.location?.country) && (
                          <span className="flex items-center gap-1.5">
                            <MapPin className="w-4 h-4 text-indigo-400/80" />
                            {[cand.location.city, cand.location.region, cand.location.country].filter(Boolean).join(', ')}
                          </span>
                        )}
                        {cand.years_experience != null && (
                          <span className="flex items-center gap-1.5">
                            <TrendingUp className="w-4 h-4 text-indigo-400/80" />
                            {cand.years_experience} yrs experience
                          </span>
                        )}
                      </div>
                    </div>

                    {/* Links */}
                    <div className="flex flex-wrap gap-2">
                      {cand.links?.linkedin && (
                        <a href={cand.links.linkedin} target="_blank" rel="noopener noreferrer"
                           className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-blue-500/20 bg-blue-500/5 text-blue-400 text-xs font-semibold hover:bg-blue-500/10 transition-colors">
                          <svg className="w-3.5 h-3.5 fill-current" viewBox="0 0 24 24"><path d="M19 3a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h14m-.5 15.5v-5.3a3.26 3.26 0 0 0-3.26-3.26c-.85 0-1.84.52-2.32 1.3v-1.11h-2.79v8.37h2.79v-4.93c0-.77.62-1.4 1.39-1.4a1.4 1.4 0 0 1 1.4 1.4v4.93h2.79M6.88 8.56a1.68 1.68 0 0 0 1.68-1.68c0-.93-.75-1.69-1.68-1.69a1.69 1.69 0 0 0-1.69 1.69c0 .93.76 1.68 1.69 1.68m1.39 9.94v-8.37H5.5v8.37h2.77z"/></svg> LinkedIn
                        </a>
                      )}
                      {cand.links?.github && (
                        <a href={cand.links.github} target="_blank" rel="noopener noreferrer"
                           className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 bg-slate-900/50 text-slate-300 text-xs font-semibold hover:bg-slate-800 transition-colors">
                          <svg className="w-3.5 h-3.5 fill-current" viewBox="0 0 24 24"><path d="M12 2A10 10 0 0 0 2 12c0 4.42 2.87 8.17 6.84 9.5.5.08.66-.23.66-.5v-1.69c-2.77.6-3.36-1.34-3.36-1.34-.46-1.16-1.11-1.47-1.11-1.47-.9-.62.07-.6.07-.6 1 .07 1.53 1.03 1.53 1.03.9 1.52 2.34 1.07 2.91.83.09-.65.35-1.09.63-1.34-2.22-.25-4.55-1.11-4.55-4.92 0-1.11.38-2 1.03-2.71-.1-.25-.45-1.29.1-2.64 0 0 .84-.27 2.75 1.02.79-.22 1.65-.33 2.5-.33.85 0 1.71.11 2.5.33 1.91-1.29 2.75-1.02 2.75-1.02.55 1.35.2 2.39.1 2.64.65.71 1.03 1.6 1.03 2.71 0 3.82-2.34 4.66-4.57 4.91.36.31.69.92.69 1.85V21c0 .27.16.59.67.5C19.14 20.16 22 16.42 22 12A10 10 0 0 0 12 2z"/></svg> GitHub
                        </a>
                      )}
                      {cand.links?.portfolio && (
                        <a href={cand.links.portfolio} target="_blank" rel="noopener noreferrer"
                           className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-violet-500/20 bg-violet-500/5 text-violet-400 text-xs font-semibold hover:bg-violet-500/10 transition-colors">
                          <Globe className="w-3.5 h-3.5" /> Portfolio
                        </a>
                      )}
                      {cand.links?.other?.map((url, i) => (
                        <a key={i} href={url} target="_blank" rel="noopener noreferrer"
                           className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 bg-slate-900/50 text-slate-400 text-xs hover:text-slate-200 transition-colors">
                          <Link2 className="w-3 h-3" /> {url.replace(/^https?:\/\//, '').split('/')[0]}
                        </a>
                      ))}
                    </div>
                  </div>

                  {/* Main content grid */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-7 pt-5">
                    {/* Left: Skills, Languages, Certifications */}
                    <div className="space-y-6">
                      {/* Skills with confidence bars */}
                      <div>
                        <h4 className="text-[11px] font-bold text-slate-500 uppercase tracking-widest mb-3 flex items-center gap-1.5">
                          <Code2 className="w-3.5 h-3.5" /> Skills
                        </h4>
                        {Array.isArray(cand.skills) && cand.skills.length > 0 ? (
                          <div className="space-y-2">
                            {cand.skills.slice(0, 12).map((skill: SkillItem, i) => {
                              const sc = getConfidenceColor(skill.confidence);
                              return (
                                <div key={i} className="space-y-0.5">
                                  <div className="flex items-center justify-between">
                                    <span className="text-xs font-semibold text-slate-200">{skill.name}</span>
                                    <span className={`text-[10px] font-mono ${sc.text}`}>{skill.confidence.toFixed(0)}%</span>
                                  </div>
                                  <ProgressBar value={skill.confidence} color={skill.confidence >= 85 ? 'indigo' : skill.confidence >= 60 ? 'amber' : 'rose'} />
                                </div>
                              );
                            })}
                            {cand.skills.length > 12 && (
                              <p className="text-[11px] text-slate-500 mt-1">+{cand.skills.length - 12} more skills</p>
                            )}
                          </div>
                        ) : (
                          <p className="text-sm text-slate-500 italic">No skills detected</p>
                        )}
                      </div>

                      {/* Certifications */}
                      {Array.isArray(cand.certifications) && cand.certifications.length > 0 && (
                        <div>
                          <h4 className="text-[11px] font-bold text-slate-500 uppercase tracking-widest mb-3 flex items-center gap-1.5">
                            <Award className="w-3.5 h-3.5" /> Certifications
                          </h4>
                          <ul className="space-y-1.5">
                            {cand.certifications.map((cert, i) => (
                              <li key={i} className="flex items-start gap-2 text-xs text-slate-300">
                                <CheckCircle2 className="w-3.5 h-3.5 text-indigo-400 shrink-0 mt-0.5" />
                                {cert}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {/* Languages */}
                      {Array.isArray(cand.languages) && cand.languages.length > 0 && (
                        <div>
                          <h4 className="text-[11px] font-bold text-slate-500 uppercase tracking-widest mb-3 flex items-center gap-1.5">
                            <Globe className="w-3.5 h-3.5" /> Languages
                          </h4>
                          <div className="flex flex-wrap gap-2">
                            {cand.languages.map((lang, i) => (
                              <span key={i} className="text-xs px-2.5 py-1 rounded-lg bg-slate-900 border border-[#1e2d50] text-slate-300">
                                {lang.language}
                                {lang.proficiency && <span className="text-slate-500 ml-1">({lang.proficiency})</span>}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>

                    {/* Right: Experience, Education */}
                    <div className="space-y-6">
                      {/* Experience */}
                      <div>
                        <h4 className="text-[11px] font-bold text-slate-500 uppercase tracking-widest mb-3 flex items-center gap-1.5">
                          <Briefcase className="w-3.5 h-3.5" /> Employment History
                        </h4>
                        {typeof cand.experience === 'number' ? (
                          <div className="p-4 bg-[#0d1327]/60 border border-[#1e2d50] rounded-xl text-slate-300 flex items-center gap-2 text-xs">
                            <Briefcase className="w-4 h-4 text-indigo-400" />
                            <span>Total Experience: <strong className="text-white font-semibold">{cand.experience}</strong> years</span>
                          </div>
                        ) : cand.experience && Array.isArray(cand.experience) && cand.experience.length > 0 ? (
                          <div className="space-y-4">
                            {(cand.experience as any[]).map((job, i) => (
                              <div key={i} className="relative pl-4 border-l-2 border-[#1e2d50]">
                                <div className="absolute left-0 top-1.5 -translate-x-[5px] w-2.5 h-2.5 rounded-full bg-indigo-500 border-2 border-slate-950" />
                                <h5 className="font-bold text-sm text-slate-100">{job.title}</h5>
                                <p className="text-xs text-slate-400 font-medium mt-0.5">{job.company}</p>
                                {(job.start || job.end) && (
                                  <p className="text-[11px] text-slate-500 font-mono mt-0.5 flex items-center gap-1">
                                    <Calendar className="w-3 h-3" />
                                    {job.start || '?'} — {job.end || 'Present'}
                                  </p>
                                )}
                                {job.summary && (
                                  <p className="text-[11px] text-slate-500 mt-1 leading-relaxed line-clamp-2">{job.summary}</p>
                                )}
                              </div>
                            ))}
                          </div>
                        ) : (
                          <p className="text-sm text-slate-500 italic">No experience listed</p>
                        )}
                      </div>

                      {/* Education */}
                      <div>
                        <h4 className="text-[11px] font-bold text-slate-500 uppercase tracking-widest mb-3 flex items-center gap-1.5">
                          <GraduationCap className="w-3.5 h-3.5" /> Education
                        </h4>
                        {Array.isArray(cand.education) && cand.education.length > 0 ? (
                          <div className="space-y-4">
                            {cand.education.map((edu, i) => (
                              <div key={i} className="relative pl-4 border-l-2 border-[#1e2d50]">
                                <div className="absolute left-0 top-1.5 -translate-x-[5px] w-2.5 h-2.5 rounded-full bg-indigo-500 border-2 border-slate-950" />
                                <h5 className="font-bold text-sm text-slate-100">{edu.degree}</h5>
                                <p className="text-xs text-slate-400 font-medium mt-0.5">{edu.institution}</p>
                                {edu.field && (
                                  <p className="text-[11px] text-slate-500 mt-0.5 flex items-center gap-1">
                                    <BookOpen className="w-3 h-3" /> {edu.field}
                                  </p>
                                )}
                                {edu.end_year && (
                                  <p className="text-[11px] text-slate-500 font-mono mt-0.5">Class of {edu.end_year}</p>
                                )}
                              </div>
                            ))}
                          </div>
                        ) : (
                          <p className="text-sm text-slate-500 italic">No education listed</p>
                        )}
                      </div>
                    </div>
                  </div>
                </div>

                {/* ── Confidence Score Card ── */}
                <div className="glass-panel p-6">
                  <div className="flex items-center justify-between gap-4 mb-4">
                    <div>
                      <h3 className="font-bold text-slate-100">Overall Confidence Score</h3>
                      <p className="text-xs text-slate-400 mt-0.5">Weighted profile completeness & field quality</p>
                    </div>
                    <div className="text-right">
                      <span className="text-3xl font-black font-mono text-indigo-400">{cand.overall_confidence.toFixed(1)}</span>
                      <span className="text-slate-500 font-bold text-sm font-mono"> / 100</span>
                    </div>
                  </div>
                  <div className="w-full bg-[#070b18] h-3 rounded-full overflow-hidden border border-[#1e2d50]/80 p-0.5">
                    <div
                      className="bg-indigo-500 h-full rounded-full transition-all duration-1000 ease-out shadow-[0_0_12px_rgba(16,185,129,0.4)]"
                      style={{ width: `${cand.overall_confidence}%` }}
                    />
                  </div>

                  {/* Per-field breakdown */}
                  {cand.confidence?.breakdown && Object.keys(cand.confidence.breakdown).length > 0 && (
                    <div className="mt-5 grid grid-cols-2 sm:grid-cols-4 gap-3">
                      {Object.entries(cand.confidence.breakdown).map(([field, score]) => {
                        const fc = getConfidenceColor(score as number);
                        return (
                          <div key={field} className="space-y-1">
                            <div className="flex justify-between items-center">
                              <span className="text-[10px] font-mono text-slate-500 capitalize">{field.replace('_', ' ')}</span>
                              <span className={`text-[10px] font-mono font-bold ${fc.text}`}>{(score as number).toFixed(0)}%</span>
                            </div>
                            <ProgressBar value={score as number} color={score as number >= 85 ? 'indigo' : score as number >= 60 ? 'amber' : 'rose'} />
                          </div>
                        );
                      })}
                    </div>
                  )}

                  <p className="mt-4 text-xs text-slate-400 flex items-start gap-1.5 leading-relaxed bg-[#070b18]/30 p-3 rounded-xl border border-[#1e2d50]/50">
                    <MessageSquare className="w-4 h-4 text-indigo-400 shrink-0 mt-0.5" />
                    This score reflects the completeness and quality of each normalized field. Missing, inferred, or unverifiable values reduce confidence.
                  </p>
                </div>

                {/* ── Explainability Accordion ── */}
                {cand.explanations && Object.keys(cand.explanations).length > 0 && (
                  <div className="space-y-2.5">
                    <h3 className="text-xs font-bold text-slate-400 uppercase tracking-widest px-1">
                      Explainability & Operation Log
                    </h3>
                    {Object.entries(cand.explanations).map(([fieldKey, exp]) => {
                      const isOpen = openAccordion === fieldKey;
                      const fieldLabel = fieldKey.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
                      return (
                        <div key={fieldKey} className="glass-panel overflow-hidden border border-[#1e2d50]/50 hover:border-slate-700/80 transition-colors">
                          <button
                            onClick={() => setOpenAccordion(isOpen ? null : fieldKey)}
                            className="w-full p-4 flex items-center justify-between gap-4 text-left select-none"
                          >
                            <div className="flex items-center gap-3">
                              <ConfidenceBadge score={exp.confidence} />
                              <span className="font-semibold text-sm text-slate-200">{fieldLabel}</span>
                            </div>
                            <div className="flex items-center gap-2">
                              <span className={`text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded border ${getStatusClass(exp.validation_status)}`}>
                                {exp.validation_status}
                              </span>
                              {isOpen ? <ChevronUp className="w-4 h-4 text-slate-500" /> : <ChevronDown className="w-4 h-4 text-slate-500" />}
                            </div>
                          </button>
                          {isOpen && (
                            <div className="px-4 pb-4 border-t border-[#1e2d50]/50 bg-slate-900/10 pt-4 space-y-3 text-xs text-slate-300">
                              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                <div>
                                  <span className="text-[10px] font-bold uppercase text-slate-500 block">Source</span>
                                  <span className="mt-0.5 block text-slate-300">{exp.source}</span>
                                </div>
                                <div>
                                  <span className="text-[10px] font-bold uppercase text-slate-500 block">Explanation</span>
                                  <span className="mt-0.5 block text-slate-300">{exp.explanation}</span>
                                </div>
                              </div>
                              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 border-t border-[#1e2d50]/50 pt-3">
                                <div>
                                  <span className="text-[10px] font-bold uppercase text-slate-500 block">Original Value</span>
                                  <span className="font-mono text-slate-400 mt-0.5 block break-all">{exp.original_value || '—'}</span>
                                </div>
                                <div>
                                  <span className="text-[10px] font-bold uppercase text-slate-500 block">Normalized Value</span>
                                  <span className="font-mono text-slate-300 mt-0.5 block break-all">
                                    {typeof exp.normalized_value === 'object'
                                      ? JSON.stringify(exp.normalized_value)
                                      : String(exp.normalized_value ?? '—')}
                                  </span>
                                </div>
                              </div>
                              {exp.operations_applied.length > 0 && (
                                <div className="border-t border-[#1e2d50]/50 pt-3">
                                  <span className="text-[10px] font-bold uppercase text-slate-500 block">Operations Applied</span>
                                  <ul className="list-disc list-inside mt-1 space-y-0.5 text-slate-400 pl-1">
                                    {exp.operations_applied.map((op, i) => <li key={i}>{op}</li>)}
                                  </ul>
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      )}

      {/* ── Provenance Tab ── */}
      {activeTab === 'provenance' && cand && (
        <div className="space-y-5">
          <div className="glass-panel p-6">
            <h3 className="text-lg font-bold text-white mb-2 flex items-center gap-2">
              <Database className="w-5 h-5 text-indigo-400" /> Canonical Schema — {cand.full_name || 'Candidate'} (ID: <span className="font-mono text-indigo-400 text-sm">{cand.candidate_id}</span>)
            </h3>
            <p className="text-sm text-slate-400">Every field provenance: where the data came from and how it was extracted.</p>
          </div>

          {/* Provenance table */}
          {Array.isArray(cand.provenance) && cand.provenance.length > 0 && (
            <div className="glass-panel overflow-hidden">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-[#1e2d50] text-left">
                    <th className="px-5 py-3 text-[11px] font-bold uppercase tracking-wider text-slate-500">Field</th>
                    <th className="px-5 py-3 text-[11px] font-bold uppercase tracking-wider text-slate-500">Source</th>
                    <th className="px-5 py-3 text-[11px] font-bold uppercase tracking-wider text-slate-500">Method</th>
                  </tr>
                </thead>
                <tbody>
                  {cand.provenance.map((prov, i) => (
                    <tr key={i} className="border-b border-[#1e2d50]/50 hover:bg-slate-800/20 transition-colors">
                      <td className="px-5 py-3 font-mono text-indigo-400 font-semibold">{prov.field}</td>
                      <td className="px-5 py-3 text-slate-300 capitalize">{prov.source?.replace(/_/g, ' ')}</td>
                      <td className="px-5 py-3">
                        <span className="px-2 py-0.5 rounded bg-slate-800 border border-slate-700 text-xs text-slate-400 font-mono">
                          {prov.method}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Raw canonical JSON preview */}
          <div className="glass-panel p-5">
            <h4 className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-3 flex items-center gap-2">
              <FileText className="w-3.5 h-3.5" /> Canonical JSON Output (preview)
            </h4>
            <pre className="text-xs font-mono bg-[#070b18] p-4 rounded-xl border border-[#1e2d50] text-slate-300 overflow-x-auto max-h-96">
              {JSON.stringify({
                candidate_id: cand.candidate_id,
                full_name: cand.full_name,
                emails: cand.emails,
                phones: cand.phones,
                location: cand.location,
                links: cand.links,
                headline: cand.headline,
                years_experience: cand.years_experience,
                skills: cand.skills,
                experience: cand.experience,
                education: cand.education,
                provenance: cand.provenance,
                overall_confidence: cand.overall_confidence,
              }, null, 2)}
            </pre>
          </div>
        </div>
      )}

      {/* ── Projected Output Tab ── */}
      {activeTab === 'projected' && data.projected_candidates && (
        <div className="space-y-5 animate-fadeIn">
          <div className="glass-panel p-6">
            <h3 className="text-lg font-bold text-white mb-2 flex items-center gap-2">
              <Database className="w-5 h-5 text-indigo-400" /> Projected Output Schema
            </h3>
            <p className="text-sm text-slate-400">
              This output has been dynamically reshaped, renamed, and normalized according to your custom configuration.
            </p>
          </div>

          {data.projection_errors && data.projection_errors.length > 0 && (
            <div className="glass-panel border-rose-500/20 bg-rose-500/5 p-5 space-y-2">
              <span className="text-xs font-bold font-mono px-2 py-0.5 rounded border border-rose-500/20 text-rose-400 bg-rose-500/10">
                Projection Validation Errors ({data.projection_errors.length})
              </span>
              <ul className="list-disc list-inside mt-2 text-xs text-rose-300 space-y-1">
                {data.projection_errors.map((err, i) => (
                  <li key={i}>{err}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="glass-panel p-5">
            <div className="flex items-center justify-between mb-3">
              <h4 className="text-xs font-bold text-slate-500 uppercase tracking-wider flex items-center gap-2">
                <FileText className="w-3.5 h-3.5" /> Projected JSON Array
              </h4>
              <button
                onClick={() => {
                  const blob = new Blob([JSON.stringify(data.projected_candidates, null, 2)], { type: 'application/json' });
                  const url = URL.createObjectURL(blob);
                  const a = document.createElement('a');
                  a.href = url;
                  a.download = 'projected_candidates.json';
                  a.click();
                  URL.revokeObjectURL(url);
                }}
                className="px-3 py-1.5 bg-indigo-500 hover:bg-indigo-400 text-slate-950 rounded-lg text-xs font-bold transition-all"
              >
                Download Projected JSON
              </button>
            </div>
            <pre className="text-xs font-mono bg-[#070b18] p-4 rounded-xl border border-[#1e2d50] text-slate-300 overflow-x-auto max-h-[70vh]">
              {JSON.stringify(data.projected_candidates, null, 2)}
            </pre>
          </div>
        </div>
      )}

      {/* ── Validation Report Tab ── */}
      {activeTab === 'report' && (
        <div className="space-y-5">
          <div className="glass-panel p-6">
            <h3 className="text-lg font-bold text-white mb-1 flex items-center gap-2">
              <ShieldAlert className="w-5 h-5 text-rose-400" /> Pipeline Validation Report
            </h3>
            <p className="text-sm text-slate-400">
              {candidates.length} profiles extracted successfully · {errors.length} row{errors.length !== 1 ? 's' : ''} rejected.
            </p>
          </div>
          {errors.length > 0 ? (
            <div className="space-y-3">
              {errors.map((err, i) => (
                <div key={i} className="glass-panel border-rose-500/20 bg-rose-500/5 p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold font-mono px-2 py-0.5 rounded border border-rose-500/20 text-rose-400 bg-rose-500/10">
                      {err.original_data?.filename ? `File: ${err.original_data.filename}` : `Row: ${err.row_index}`}
                    </span>
                  </div>
                  <div>
                    <span className="text-[10px] font-bold uppercase text-rose-400 tracking-wider block">Errors</span>
                    <ul className="list-disc list-inside mt-1 space-y-0.5 text-sm text-rose-200">
                      {err.errors.map((msg, idx) => <li key={idx}>{msg}</li>)}
                    </ul>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="glass-panel p-10 text-center flex flex-col items-center gap-3">
              <CheckCircle2 className="w-12 h-12 text-indigo-400" />
              <h4 className="font-bold text-white text-lg">All records processed successfully!</h4>
              <p className="text-sm text-slate-500 max-w-md">No files were rejected. All records passed validation and have been extracted into canonical profiles.</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
