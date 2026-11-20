import React, { useState, useEffect, useRef } from 'react';
import { X, Users, Globe, Film, Activity, RefreshCw, ShieldCheck, Clock, ExternalLink, CheckCircle2, AlertTriangle } from 'lucide-react';

interface AdminStatsModalProps {
  isOpen: boolean;
  onClose: () => void;
  stats: any;
  onRefresh: () => void;
  isLoading: boolean;
}

export const AdminStatsModal: React.FC<AdminStatsModalProps> = ({
  isOpen,
  onClose,
  stats,
  onRefresh,
  isLoading,
}) => {
  const [tab, setTab] = useState<'overview' | 'creators' | 'visitors' | 'queue'>('overview');
  const [cookiesStatus, setCookiesStatus] = useState<{ has_cookies: boolean; size?: number; updated_at?: string } | null>(null);
  const [uploadingCookies, setUploadingCookies] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const fetchCookiesStatus = async () => {
    try {
      const res = await fetch('/api/admin/cookies', {
        headers: { 'X-Admin-Key': 'ansh7' }
      });
      if (res.ok) setCookiesStatus(await res.json());
    } catch {}
  };

  useEffect(() => {
    if (isOpen) {
      fetchCookiesStatus();
    }
  }, [isOpen]);

  const handleUploadCookies = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadingCookies(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await fetch('/api/admin/cookies', {
        method: 'POST',
        headers: { 'X-Admin-Key': 'ansh7' },
        body: fd
      });
      if (res.ok) {
        alert('cookies.txt uploaded successfully! YouTube anti-bot checks are now bypassed.');
        fetchCookiesStatus();
      } else {
        alert('Failed to upload cookies file. Please ensure it is a valid Netscape cookies.txt.');
      }
    } catch (err) {
      alert('Upload error: ' + err);
    } finally {
      setUploadingCookies(false);
    }
  };

  if (!isOpen || !stats) return null;

  const totalVisitors = stats.total_visitors || 0;
  const totalUsers = stats.total_users || 0;
  const totalClips = stats.total_clips || 0;
  const totalJobs = stats.total_jobs || 0;
  const activeJobs = stats.active_jobs || [];
  const topCreators = stats.top_creators || [];
  const recentVisitors = stats.recent_visitors || [];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-md animate-fade-in">
      <div className="bg-zinc-900 border border-emerald-500/30 rounded-2xl w-full max-w-4xl max-h-[90vh] flex flex-col shadow-2xl shadow-emerald-950/40 overflow-hidden">
        
        {/* Modal Header */}
        <div className="px-6 py-4 border-b border-zinc-800 flex items-center justify-between bg-zinc-950/60">
          <div className="flex items-center space-x-3">
            <div className="w-9 h-9 rounded-xl bg-emerald-500/20 border border-emerald-500/40 flex items-center justify-center text-emerald-400">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <h2 className="text-lg font-bold text-white tracking-wide">Admin Live Command Center</h2>
                <span className="flex items-center space-x-1 px-2 py-0.5 rounded-full bg-emerald-950 border border-emerald-800 text-emerald-400 text-[10px] font-mono">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping mr-1" />
                  LIVE ONLY FOR YOU
                </span>
              </div>
              <p className="text-xs text-zinc-400">Real-time visitor and community usage telemetry</p>
            </div>
          </div>

          <div className="flex items-center space-x-2">
            <button
              onClick={onRefresh}
              disabled={isLoading}
              className="p-2 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-300 hover:text-white transition disabled:opacity-50"
              title="Refresh Stats"
            >
              <RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin text-emerald-400' : ''}`} />
            </button>
            <button
              onClick={onClose}
              className="p-2 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-400 hover:text-white transition"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* 4 Quick Stat Cards */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 p-6 pb-2">
          <div className="bg-zinc-950 border border-zinc-800/80 rounded-xl p-3.5 flex flex-col justify-between">
            <div className="flex items-center justify-between text-zinc-400 mb-2">
              <span className="text-xs font-medium">Total Visitors</span>
              <Globe className="w-4 h-4 text-sky-400" />
            </div>
            <div className="flex items-baseline space-x-1.5">
              <span className="text-2xl font-bold font-mono text-white">{totalVisitors}</span>
              <span className="text-[10px] text-zinc-500">devices</span>
            </div>
          </div>

          <div className="bg-zinc-950 border border-zinc-800/80 rounded-xl p-3.5 flex flex-col justify-between">
            <div className="flex items-center justify-between text-zinc-400 mb-2">
              <span className="text-xs font-medium">Clip Creators</span>
              <Users className="w-4 h-4 text-emerald-400" />
            </div>
            <div className="flex items-baseline space-x-1.5">
              <span className="text-2xl font-bold font-mono text-emerald-400">{totalUsers}</span>
              <span className="text-[10px] text-zinc-500">users</span>
            </div>
          </div>

          <div className="bg-zinc-950 border border-zinc-800/80 rounded-xl p-3.5 flex flex-col justify-between">
            <div className="flex items-center justify-between text-zinc-400 mb-2">
              <span className="text-xs font-medium">Jobs Submitted</span>
              <Activity className="w-4 h-4 text-amber-400" />
            </div>
            <div className="flex items-baseline space-x-1.5">
              <span className="text-2xl font-bold font-mono text-amber-400">{totalJobs}</span>
              <span className="text-[10px] text-zinc-500">queued</span>
            </div>
          </div>

          <div className="bg-zinc-950 border border-zinc-800/80 rounded-xl p-3.5 flex flex-col justify-between">
            <div className="flex items-center justify-between text-zinc-400 mb-2">
              <span className="text-xs font-medium">Viral Reels Made</span>
              <Film className="w-4 h-4 text-rose-400" />
            </div>
            <div className="flex items-baseline space-x-1.5">
              <span className="text-2xl font-bold font-mono text-rose-400">{totalClips}</span>
              <span className="text-[10px] text-zinc-500">shorts</span>
            </div>
          </div>
        </div>

        {/* Tab Buttons */}
        <div className="flex border-b border-zinc-800 px-6 gap-2 text-xs font-medium text-zinc-400">
          <button
            onClick={() => setTab('overview')}
            className={`py-3 px-3 border-b-2 font-semibold transition ${
              tab === 'overview'
                ? 'border-emerald-500 text-emerald-400'
                : 'border-transparent hover:text-zinc-200'
            }`}
          >
            Overview & Status
          </button>
          <button
            onClick={() => setTab('queue')}
            className={`py-3 px-3 border-b-2 font-semibold transition flex items-center space-x-1.5 ${
              tab === 'queue'
                ? 'border-emerald-500 text-emerald-400'
                : 'border-transparent hover:text-zinc-200'
            }`}
          >
            <span>Live Queue</span>
            {activeJobs.length > 0 && (
              <span className="px-1.5 py-0.2 rounded-full bg-amber-500/20 text-amber-400 font-mono text-[10px]">
                {activeJobs.length}
              </span>
            )}
          </button>
          <button
            onClick={() => setTab('creators')}
            className={`py-3 px-3 border-b-2 font-semibold transition ${
              tab === 'creators'
                ? 'border-emerald-500 text-emerald-400'
                : 'border-transparent hover:text-zinc-200'
            }`}
          >
            Active Creators ({topCreators.length})
          </button>
          <button
            onClick={() => setTab('visitors')}
            className={`py-3 px-3 border-b-2 font-semibold transition ${
              tab === 'visitors'
                ? 'border-emerald-500 text-emerald-400'
                : 'border-transparent hover:text-zinc-200'
            }`}
          >
            Visitor IPs ({recentVisitors.length})
          </button>
        </div>

        {/* Tab Content */}
        <div className="p-6 overflow-y-auto max-h-[50vh] space-y-4">
          
          {tab === 'overview' && (
            <div className="space-y-4">
              <div className="bg-zinc-950 p-4 rounded-xl border border-zinc-800 text-xs space-y-3">
                <div className="font-semibold text-zinc-300 flex items-center justify-between">
                  <span>Job Status Breakdown</span>
                  <span className="text-[10px] text-zinc-500 font-mono">SQLite DB Telemetry</span>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  {Object.entries(stats.status_counts || {}).map(([st, cnt]: [string, any]) => (
                    <div key={st} className="bg-zinc-900/60 p-2.5 rounded-lg border border-zinc-800/80">
                      <div className="text-[10px] uppercase font-mono text-zinc-400">{st}</div>
                      <div className="text-lg font-bold font-mono text-white mt-0.5">{cnt}</div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="bg-zinc-950 p-4 rounded-xl border border-zinc-800 text-xs">
                <div className="font-semibold text-zinc-300 mb-2">WhatsApp Community Conversion Rate</div>
                <div className="flex items-center space-x-3 text-zinc-400">
                  <div className="text-3xl font-extrabold font-mono text-emerald-400">
                    {totalVisitors > 0 ? ((totalUsers / totalVisitors) * 100).toFixed(1) : 0}%
                  </div>
                  <div>
                    <p className="text-white font-medium">{totalUsers} out of {totalVisitors} visitors tried the app</p>
                    <p className="text-zinc-500 text-[11px]">High engagement rate from your WhatsApp link share!</p>
                  </div>
                </div>
              </div>

              {/* YouTube Cookies Anti-Bot Protection */}
              <div className="bg-zinc-950 p-4 rounded-xl border border-zinc-800 text-xs space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center space-x-2">
                    <span className="text-base">🍪</span>
                    <span className="font-semibold text-zinc-200">YouTube Anti-Bot Protection (cookies.txt)</span>
                  </div>
                  <span className={`px-2.5 py-0.5 rounded-full font-mono text-[10px] font-bold ${
                    cookiesStatus?.has_cookies
                      ? 'bg-emerald-950 text-emerald-400 border border-emerald-800'
                      : 'bg-rose-950 text-rose-400 border border-rose-800'
                  }`}>
                    {cookiesStatus?.has_cookies ? 'ACTIVE & PROTECTED' : 'MISSING (RATE-LIMITED)'}
                  </span>
                </div>

                <p className="text-zinc-400 text-[11px] leading-relaxed">
                  {cookiesStatus?.has_cookies
                    ? `Active Netscape cookies file loaded (${(cookiesStatus.size! / 1024).toFixed(1)} KB). All community YouTube requests authenticate through this file, bypassing YouTube's bot rate checks.`
                    : 'Over 115 requests in 2 hours caused YouTube to rate-limit this server IP with "Sign in to confirm you\'re not a bot". Uploading a cookies.txt file removes this lock permanently for all visitors.'}
                </p>

                <div className="flex flex-wrap items-center gap-3 pt-1">
                  <input
                    type="file"
                    ref={fileInputRef}
                    onChange={handleUploadCookies}
                    accept=".txt"
                    className="hidden"
                  />
                  <button
                    onClick={() => fileInputRef.current?.click()}
                    disabled={uploadingCookies}
                    className="px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-xs transition flex items-center space-x-1.5 shadow-md shadow-emerald-950 disabled:opacity-50"
                  >
                    <span>{uploadingCookies ? 'Uploading...' : 'Upload cookies.txt'}</span>
                  </button>
                  <a
                    href="https://chromewebstore.google.com/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc"
                    target="_blank"
                    rel="noreferrer"
                    className="text-xs text-sky-400 hover:text-sky-300 underline flex items-center space-x-1"
                  >
                    <span>Get Free Chrome/Edge Extension</span>
                    <ExternalLink className="w-3 h-3" />
                  </a>
                </div>
              </div>
            </div>
          )}

          {tab === 'queue' && (
            <div className="space-y-2">
              {activeJobs.length === 0 ? (
                <div className="text-center py-10 text-zinc-500 text-xs">
                  ✅ Queue is currently empty. All submitted jobs are finished!
                </div>
              ) : (
                activeJobs.map((j: any) => (
                  <div key={j.id} className="p-3 bg-zinc-950 border border-zinc-800 rounded-xl text-xs space-y-2">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center space-x-2">
                        <span className="font-mono text-amber-400 font-bold">{j.id}</span>
                        <span className="px-2 py-0.5 rounded bg-zinc-800 text-[10px] font-mono text-zinc-400">{j.user_id}</span>
                      </div>
                      <span className="font-mono text-xs text-rose-400 font-bold">{j.progress}% ({j.stage})</span>
                    </div>
                    <div className="text-zinc-400 truncate font-mono text-[11px]">{j.url}</div>
                  </div>
                ))
              )}
            </div>
          )}

          {tab === 'creators' && (
            <div className="space-y-2">
              <div className="text-xs text-zinc-400 mb-2">Unique creators who pasted YouTube links:</div>
              <div className="divide-y divide-zinc-800/80 bg-zinc-950 rounded-xl border border-zinc-800 overflow-hidden text-xs">
                {topCreators.map((c: any, idx: number) => (
                  <div key={c.user_id} className="p-3 flex items-center justify-between hover:bg-zinc-900/40 transition">
                    <div className="flex items-center space-x-2.5">
                      <span className="font-mono text-zinc-500 w-5">#{idx + 1}</span>
                      <span className="font-mono text-zinc-300 font-semibold">{c.user_id}</span>
                    </div>
                    <div className="flex items-center space-x-4">
                      <span className="px-2 py-0.5 rounded bg-emerald-950 border border-emerald-800 text-emerald-400 font-mono font-bold text-[11px]">
                        {c.jobs_count} {c.jobs_count === 1 ? 'job' : 'jobs'}
                      </span>
                      <span className="text-[10px] text-zinc-500 font-mono hidden sm:inline">
                        {c.last_active ? new Date(c.last_active).toLocaleTimeString() : ''}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {tab === 'visitors' && (
            <div className="space-y-2">
              <div className="text-xs text-zinc-400 mb-2">Recent external IP addresses opening the Cloudflare tunnel:</div>
              <div className="divide-y divide-zinc-800/80 bg-zinc-950 rounded-xl border border-zinc-800 overflow-hidden text-xs">
                {recentVisitors.map((v: any) => (
                  <div key={v.ip} className="p-3 flex items-center justify-between hover:bg-zinc-900/40 transition font-mono text-[11px]">
                    <div className="flex items-center space-x-2">
                      <span className="px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-300 text-[10px]">{v.country}</span>
                      <span className="text-zinc-200">{v.ip}</span>
                    </div>
                    <div className="flex items-center space-x-3 text-zinc-500 text-[10px]">
                      <span className="truncate max-w-[150px] sm:max-w-[220px] hidden sm:inline">{v.user_agent}</span>
                      <span className="text-emerald-400 font-bold">{v.visit_count}x</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

        </div>

        {/* Footer */}
        <div className="px-6 py-3 border-t border-zinc-800 bg-zinc-950/80 flex items-center justify-between text-xs text-zinc-500">
          <span>Auto-refreshes every 6 seconds</span>
          <button
            onClick={onClose}
            className="px-4 py-1.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-200 font-medium transition"
          >
            Close
          </button>
        </div>

      </div>
    </div>
  );
};
