import { useState, useEffect } from 'react';
import { UploadPage } from './pages/UploadPage';
import { CandidateProfilePage } from './pages/CandidateProfilePage';
import type { BatchProcessingResponse } from './services/api';
import { Layers } from 'lucide-react';
import './App.css';

function App() {
  const [pipelineData, setPipelineData] = useState<BatchProcessingResponse | null>(null);
  const [backendStatus, setBackendStatus] = useState<'checking' | 'online' | 'offline'>('checking');

  useEffect(() => {
    const checkBackend = async () => {
      try {
        const res = await fetch('http://localhost:8000/api/health');
        if (res.ok) {
          setBackendStatus('online');
        } else {
          setBackendStatus('offline');
        }
      } catch {
        setBackendStatus('offline');
      }
    };
    checkBackend();
  }, []);

  const handleUploadSuccess = (data: BatchProcessingResponse) => {
    setPipelineData(data);
  };

  const handleReset = () => {
    setPipelineData(null);
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#070b18] text-slate-100 bg-grid">
      {/* Top Header */}
      <header className="border-b border-[#1e2d50] bg-[#070b18]/90 backdrop-blur-md sticky top-0 z-50 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-xl bg-indigo-500/10 text-indigo-400 border border-indigo-500/20 shadow-lg shadow-indigo-500/5">
            <Layers className="w-5 h-5" />
          </div>
          <div>
            <h1 className="font-extrabold text-sm tracking-wider uppercase bg-gradient-to-r from-indigo-400 via-violet-300 to-blue-300 bg-clip-text text-transparent">
              TransFlow · Candidate Normalizer
            </h1>
            <p className="text-[10px] text-slate-500 font-mono tracking-widest">PIPELINE V2.0 · HYBRID CONFIDENCE ENGINE</p>
          </div>
        </div>

        {/* Backend status */}
        <div className="flex items-center gap-2">
          {backendStatus === 'checking' && (
            <span className="inline-flex items-center gap-1.5 text-xs text-slate-400">
              <span className="w-2 h-2 rounded-full bg-slate-600 animate-pulse" />
              Connecting API...
            </span>
          )}
          {backendStatus === 'online' && (
            <span className="inline-flex items-center gap-1.5 text-xs text-indigo-400 bg-indigo-500/5 px-2.5 py-1 rounded-full border border-indigo-500/20">
              <span className="w-2 h-2 rounded-full bg-indigo-500 animate-pulse" />
              API Connected
            </span>
          )}
          {backendStatus === 'offline' && (
            <span className="inline-flex items-center gap-1.5 text-xs text-rose-400 bg-rose-500/5 px-2.5 py-1 rounded-full border border-rose-500/20 animate-pulse">
              <span className="w-2 h-2 rounded-full bg-rose-500" />
              API Offline
            </span>
          )}
        </div>
      </header>

      {/* Main */}
      <main className="flex-1 py-12">
        {pipelineData === null ? (
          <UploadPage onSuccess={handleUploadSuccess} />
        ) : (
          <CandidateProfilePage data={pipelineData} onReset={handleReset} />
        )}
      </main>


    </div>
  );
}

export default App;
