import React, { useState, useEffect } from 'react';
import { Play, Sparkles, ChevronDown, ChevronUp, Layers, Sliders, Shield, History, ExternalLink, RefreshCw, Loader2, Zap, Clock, Crown } from 'lucide-react';
import { Header } from './components/Header';
import { JobProgress } from './components/JobProgress';
import { ClipCard } from './components/ClipCard';
import { LayoutEditorModal } from './components/LayoutEditorModal';
import { SettingsModal } from './components/SettingsModal';
import { LiveMonitor } from './components/LiveMonitor';
import { AdminStatsModal } from './components/AdminStatsModal';
import { VipUpgradeModal } from './components/VipUpgradeModal';
import { Job, Clip, Template } from './types';

export const App: React.FC = () => {
  const [url, setUrl] = useState('');
  const [clipsCount, setClipsCount] = useState(4);
  const [minLen, setMinLen] = useState(15);
  const [maxLen, setMaxLen] = useState(35);
  const [fromMiddle, setFromMiddle] = useState(true);
  const [template, setTemplate] = useState('classic-white');
  const [quality, setQuality] = useState<'fast' | 'hd' | 'ultra'>('hd');
  const [useLlm, setUseLlm] = useState(false);
  const [section, setSection] = useState('');
  const [showOptions, setShowOptions] = useState(false);
  const [activeTab, setActiveTab] = useState<'vod' | 'live'>('vod');

  // App state
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [currentJob, setCurrentJob] = useState<Job | null>(null);
  const [clips, setClips] = useState<Clip[]>([]);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [health, setHealth] = useState<any>(null);
  const [pastJobs, setPastJobs] = useState<Job[]>([]);

  // Modals
  const [showLayoutModal, setShowLayoutModal] = useState(false);
  const [showSettingsModal, setShowSettingsModal] = useState(false);
  const [showVipModal, setShowVipModal] = useState(false);
  const [vipStatus, setVipStatus] = useState<any>(null);
  const [geminiKey, setGeminiKey] = useState(localStorage.getItem('gemini_key') || '');
  const [whisperModel, setWhisperModel] = useState(localStorage.getItem('whisper_model') || 'tiny');
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Admin Controls (Visible ONLY when ?admin=ansh7 is in the URL)
  const [isAdmin, setIsAdmin] = useState<boolean>(() => {
    const urlParams = new URLSearchParams(window.location.search);
    const hasAdminParam = urlParams.get('admin') === 'ansh7' || urlParams.get('key') === 'ansh7';
    if (!hasAdminParam) {
      // Clear any stored token so the normal link is 100% clean for regular visitors
      localStorage.removeItem('gta_admin_token');
      return false;
    }
    return true;
  });
  const [adminStats, setAdminStats] = useState<any>(null);
  const [showAdminModal, setShowAdminModal] = useState(false);
  const [adminModalTab, setAdminModalTab] = useState<'overview' | 'keys'>('overview');
  const [isAdminLoading, setIsAdminLoading] = useState(false);

  const fetchAdminStats = async () => {
    if (!isAdmin) return;
    setIsAdminLoading(true);
    try {
      const res = await fetch('/api/admin/stats', {
        headers: { 'X-Admin-Key': 'ansh7' }
      });
      if (res.ok) {
        setAdminStats(await res.json());
      }
    } catch (e) {
      console.error('Failed to load admin telemetry:', e);
    } finally {
      setIsAdminLoading(false);
    }
  };

  const handleUnlockAdmin = () => {
    const pin = prompt('Enter Admin Secret PIN to unlock live telemetry:');
    if (pin === 'ansh7') {
      localStorage.setItem('gta_admin_token', 'ansh7');
      setIsAdmin(true);
      alert('👑 Admin Live Counter Unlocked!');
    } else if (pin) {
      alert('❌ Incorrect PIN.');
    }
  };

  useEffect(() => {
    if (isAdmin) {
      fetchAdminStats();
      const interval = setInterval(fetchAdminStats, 6000);
      return () => clearInterval(interval);
    }
  }, [isAdmin]);

  // Load initial health & templates
  useEffect(() => {
    fetchHealth();
    fetchTemplates();
    fetchPastJobs();
    fetchVipStatus();
  }, []);

  // Polling active job
  useEffect(() => {
    if (!activeJobId) return;

    let isDoneOrFailed = false;
    const poll = async () => {
      if (isDoneOrFailed) return;
      try {
        const res = await fetch(`/api/jobs/${activeJobId}`);
        if (!res.ok) return;
        const jobData: Job = await res.json();
        setCurrentJob(jobData);

        if (jobData.status === 'done' || jobData.status === 'failed') {
          isDoneOrFailed = true;
          if (jobData.status === 'done') {
            fetchClips(activeJobId);
          }
        }
      } catch (err) {
        console.error('Failed to poll job status:', err);
      }
    };

    poll();
    const interval = setInterval(() => {
      if (!isDoneOrFailed) {
        poll();
      } else {
        clearInterval(interval);
      }
    }, 2000);

    return () => clearInterval(interval);
  }, [activeJobId]);

  const fetchHealth = async () => {
    try {
      const res = await fetch('/api/health');
      if (res.ok) setHealth(await res.json());
    } catch {}
  };

  const fetchTemplates = async () => {
    try {
      const res = await fetch('/api/templates');
      if (res.ok) setTemplates(await res.json());
    } catch {}
  };

  const getUserId = (): string => {
    let uid = localStorage.getItem('gta_clipper_user_id');
    if (!uid) {
      uid = 'usr_' + Math.random().toString(36).substring(2, 9) + '_' + Date.now().toString(36);
      localStorage.setItem('gta_clipper_user_id', uid);
    }
    return uid;
  };

  const fetchVipStatus = async () => {
    try {
      const res = await fetch('/api/license/status', {
        headers: { 'X-User-Id': getUserId() }
      });
      if (res.ok) {
        setVipStatus(await res.json());
      }
    } catch (e) {
      console.error('Failed to load VIP status:', e);
    }
  };

  const fetchPastJobs = async () => {
    try {
      const res = await fetch('/api/jobs', {
        headers: { 'X-User-Id': getUserId() }
      });
      if (res.ok) {
        const list: Job[] = await res.json();
        setPastJobs(list);
        if (list.length > 0) {
          if (!activeJobId) {
            // Default to user's latest finished job if present
            const latest = list[0];
            setActiveJobId(latest.id);
            setCurrentJob(latest);
            if (latest.status === 'done') {
              fetchClips(latest.id);
            }
          }
        } else {
          // If this user has no jobs, never show other users' clips or jobs
          setPastJobs([]);
          setClips([]);
          setActiveJobId(null);
          setCurrentJob(null);
        }
      }
    } catch {}
  };

  const fetchClips = async (jobId: string) => {
    try {
      const res = await fetch(`/api/jobs/${jobId}/clips`, {
        headers: { 'X-User-Id': getUserId() }
      });
      if (res.ok) {
        const data = await res.json();
        setClips(data.clips || []);
      }
    } catch (err) {
      console.error('Failed to load clips:', err);
    }
  };

  const handleCancelJob = async () => {
    if (!activeJobId) return;
    try {
      const res = await fetch(`/api/jobs/${activeJobId}/cancel`, {
        method: 'POST',
        headers: {
          'X-User-Id': getUserId(),
          ...(isAdmin ? { 'X-Admin-Key': 'ansh7' } : {})
        }
      });
      if (res.ok) {
        if (currentJob) {
          setCurrentJob({
            ...currentJob,
            status: 'failed',
            stage: 'Cancelled',
            error: 'Cancelled by user request.'
          });
        }
      }
    } catch (err) {
      console.error('Failed to cancel job:', err);
    }
  };

  const handleStartJob = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!url.trim() || isSubmitting) return;

    setIsSubmitting(true);
    try {
      const res = await fetch('/api/jobs', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-User-Id': getUserId()
        },
        body: JSON.stringify({
          url: url.trim(),
          clips: Number(clipsCount),
          min_len: Number(minLen),
          max_len: Number(maxLen),
          from_middle: fromMiddle,
          template,
          use_llm: useLlm,
          section: section.trim() ? section.trim() : null,
          whisper_model: 'tiny',
          quality,
        }),
      });

      if (res.status === 402) {
        setShowVipModal(true);
        return;
      }

      if (!res.ok) {
        const err = await res.json();
        alert(err.detail || 'Failed to submit job.');
        return;
      }

      const data = await res.json();
      setActiveJobId(data.job_id);
      setClips([]);
      fetchPastJobs();
      fetchVipStatus();
    } catch (err) {
      alert(`Submission error: ${err}`);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleRerenderClip = async (clipId: string, start: number, end: number, newTemplate: string) => {
    if (!activeJobId) return;
    const res = await fetch(`/api/jobs/${activeJobId}/clips/${clipId}/rerender`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ start, end, template: newTemplate }),
    });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || 'Re-render failed');
    }
    await fetchClips(activeJobId);
  };

  const handleSaveLayout = async (facecamBox: { x: number; y: number; w: number; h: number }) => {
    if (!activeJobId) return;
    const res = await fetch(`/api/jobs/${activeJobId}/layout`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ facecam_box: facecamBox }),
    });
    if (res.ok) {
      const jobRes = await fetch(`/api/jobs/${activeJobId}`);
      if (jobRes.ok) setCurrentJob(await jobRes.json());
    }
  };

  return (
    <div className="min-h-screen bg-dark-950 flex flex-col font-sans">
      <Header 
        health={health} 
        onOpenSettings={() => setShowSettingsModal(true)}
        isAdmin={isAdmin}
        adminStats={adminStats}
        onOpenAdmin={() => {
          setAdminModalTab('overview');
          setShowAdminModal(true);
        }}
        onOpenKeyGen={() => {
          setAdminModalTab('keys');
          setShowAdminModal(true);
        }}
        onUnlockAdmin={handleUnlockAdmin}
        isVip={vipStatus?.is_vip}
        vipDaysLeft={vipStatus?.days_left}
        onOpenVipModal={() => setShowVipModal(true)}
      />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-10">
        {/* Mode Switcher Tabs */}
        <div className="flex items-center justify-center">
          <div className="bg-zinc-900 border border-zinc-800 p-1.5 rounded-2xl flex items-center space-x-2 shadow-2xl">
            <button
              onClick={() => setActiveTab('vod')}
              className={`px-5 py-2.5 rounded-xl text-xs font-bold transition flex items-center space-x-2 ${
                activeTab === 'vod'
                  ? 'bg-rose-600 text-white shadow-lg shadow-rose-950/50'
                  : 'text-zinc-400 hover:text-white'
              }`}
            >
              <span>🎬 Video / VOD Clipper</span>
            </button>
            <button
              onClick={() => setActiveTab('live')}
              className={`px-5 py-2.5 rounded-xl text-xs font-bold transition flex items-center space-x-2 ${
                activeTab === 'live'
                  ? 'bg-gradient-to-r from-red-600 to-rose-600 text-white shadow-lg shadow-red-950/50'
                  : 'text-zinc-400 hover:text-white'
              }`}
            >
              <span className="w-2.5 h-2.5 rounded-full bg-red-400 animate-pulse inline-block" />
              <span>🔴 Live Stream Auto-Clipper (Chat Pulse)</span>
            </button>
          </div>
        </div>

        {activeTab === 'live' ? (
          <LiveMonitor />
        ) : (
          <>
            {/* Hero Section & Video Link Input */}
            <section className="text-center max-w-3xl mx-auto space-y-4">
          <div className="inline-flex items-center space-x-2 px-3 py-1 rounded-full bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs font-semibold">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Autonomous Vertical Split-Screen AI Clipper</span>
          </div>

          <h1 className="text-4xl sm:text-5xl font-extrabold text-white tracking-tight">
            Turn Long Streams Into <span className="text-transparent bg-clip-text bg-gradient-to-r from-rose-500 via-pink-500 to-amber-400">Viral Shorts</span>
          </h1>

          <p className="text-sm sm:text-base text-zinc-400 max-w-xl mx-auto">
            Paste one stream link. We automatically lock onto the facecam reaction, center-crop the gameplay, score viral moments, and burn animated highlighted subtitles.
          </p>

          {/* Form */}
          <form onSubmit={handleStartJob} className="mt-6 space-y-3">
            <div className="flex flex-col sm:flex-row items-center gap-2 p-1.5 rounded-2xl bg-zinc-900 border border-zinc-800 shadow-2xl focus-within:border-rose-500/60 transition">
              <input
                type="text"
                placeholder="Paste YouTube video/stream URL or local MP4 path..."
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                className="w-full px-4 py-3 bg-transparent text-white placeholder-zinc-500 text-sm focus:outline-none"
              />
              <button
                type="submit"
                disabled={isSubmitting}
                className="w-full sm:w-auto px-7 py-3 rounded-xl bg-gradient-to-r from-rose-600 to-pink-600 hover:from-rose-500 hover:to-pink-500 disabled:opacity-50 text-white font-bold text-sm tracking-wide shadow-lg shadow-rose-950/50 flex items-center justify-center space-x-2 shrink-0 transition"
              >
                {isSubmitting ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Starting Clip...</span>
                  </>
                ) : (
                  <>
                    <Play className="w-4 h-4 fill-white" />
                    <span>Create Clips</span>
                  </>
                )}
              </button>
            </div>

            {/* Controls: Clips Count & Quality Selector */}
            <div className="bg-zinc-900/90 border border-zinc-800 rounded-2xl p-3.5 max-w-xl mx-auto shadow-xl space-y-3">
              {/* Row 1: Clips Count Selector */}
              <div className="flex flex-col sm:flex-row items-center justify-between gap-2.5 pb-2.5 border-b border-zinc-800/80">
                <div className="flex items-center space-x-1.5 text-xs text-zinc-300 font-semibold self-start sm:self-auto">
                  <Layers className="w-3.5 h-3.5 text-amber-400" />
                  <span>Clips to Cut:</span>
                </div>

                <div className="flex items-center gap-1.5 p-1 bg-zinc-950 rounded-xl border border-zinc-800 w-full sm:w-auto overflow-x-auto">
                  {[2, 4, 6, 8, 10].map((num) => (
                    <button
                      key={num}
                      type="button"
                      onClick={() => setClipsCount(num)}
                      className={`flex-1 sm:flex-initial px-3 py-1.5 rounded-lg text-xs font-bold transition flex items-center justify-center space-x-1 cursor-pointer ${
                        clipsCount === num
                          ? 'bg-amber-500/20 text-amber-300 border border-amber-400/60 shadow-sm'
                          : 'text-zinc-400 hover:text-zinc-200'
                      }`}
                    >
                      <span>{num} Clips</span>
                      {num === 4 && (
                        <span className="text-[9px] uppercase font-mono px-1 py-0.2 rounded bg-amber-500/30 text-amber-300 ml-1 hidden sm:inline">
                          Best
                        </span>
                      )}
                    </button>
                  ))}
                </div>
              </div>

              {/* Row 2: Quality Selector */}
              <div className="flex flex-col sm:flex-row items-center justify-between gap-2.5">
                <div className="flex items-center space-x-1.5 text-xs text-zinc-300 font-semibold self-start sm:self-auto">
                  <Sparkles className="w-3.5 h-3.5 text-rose-400" />
                  <span>Reel Quality:</span>
                </div>

                <div className="flex items-center gap-1 p-1 bg-zinc-950 rounded-xl border border-zinc-800 w-full sm:w-auto">
                  <button
                    type="button"
                    onClick={() => setQuality('fast')}
                    className={`flex-1 sm:flex-initial px-3 py-1.5 rounded-lg text-xs font-semibold transition flex items-center justify-center space-x-1.5 ${
                      quality === 'fast'
                        ? 'bg-zinc-800 text-amber-400 border border-amber-500/40 shadow-sm'
                        : 'text-zinc-400 hover:text-zinc-200'
                    }`}
                  >
                    <Zap className="w-3.5 h-3.5" />
                    <span>⚡ Fast (720p)</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setQuality('hd')}
                    className={`flex-1 sm:flex-initial px-3 py-1.5 rounded-lg text-xs font-semibold transition flex items-center justify-center space-x-1.5 ${
                      quality === 'hd'
                        ? 'bg-rose-950/90 text-rose-300 border border-rose-500/60 shadow-sm shadow-rose-950/50'
                        : 'text-zinc-400 hover:text-zinc-200'
                    }`}
                  >
                    <Sparkles className="w-3.5 h-3.5 text-rose-400" />
                    <span>🌟 HD 1080p (Recommended)</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setQuality('ultra')}
                    className={`flex-1 sm:flex-initial px-3 py-1.5 rounded-lg text-xs font-semibold transition flex items-center justify-center space-x-1.5 ${
                      quality === 'ultra'
                        ? 'bg-indigo-950/90 text-indigo-300 border border-indigo-500/60 shadow-sm'
                        : 'text-zinc-400 hover:text-zinc-200'
                    }`}
                  >
                    <Crown className="w-3.5 h-3.5 text-indigo-400" />
                    <span>💎 Ultra</span>
                  </button>
                </div>
              </div>

              {/* Dynamic On-Screen Time & Quality Notice */}
              <div className="mt-2 pt-2 border-t border-zinc-800/80 flex items-center justify-between text-xs">
                <div className="flex items-center space-x-2">
                  <Clock className="w-3.5 h-3.5 text-zinc-400" />
                  <span className="text-zinc-300">
                    Estimated Time:{' '}
                    <strong className="text-white font-mono">
                      {quality === 'fast' ? '~20 – 30s' : quality === 'hd' ? '~40 – 60s' : '~70 – 90s'}
                    </strong>
                  </span>
                </div>
                <span className="text-zinc-500 text-[11px] hidden sm:inline">
                  {quality === 'fast' && '⚡ 720p standard, fast preview'}
                  {quality === 'hd' && '🌟 Razor-sharp 1080p facecam & gameplay (Ideal for Reels & Shorts)'}
                  {quality === 'ultra' && '💎 1440p master source with Lanczos sharpness filter'}
                </span>
              </div>
            </div>

            {/* Quick Presets / Examples */}
            <div className="flex flex-wrap items-center justify-center gap-2 text-xs text-zinc-400 pt-1">
              <span className="text-zinc-500">Quick Test:</span>
              <button
                type="button"
                onClick={() => setUrl('https://www.youtube.com/live/LMbea5SozeM')}
                className="hover:text-rose-400 underline transition"
              >
                Mythpat GTA 6 Live
              </button>
              <span>•</span>
              <button
                type="button"
                onClick={() => setUrl('data/downloads/2176ccad4e9fded2_sec_0_600.mp4')}
                className="hover:text-rose-400 underline transition"
              >
                Cached Local Stream Slice
              </button>
            </div>

            {/* Options Toggle */}
            <div className="pt-2">
              <button
                type="button"
                onClick={() => setShowOptions(!showOptions)}
                className="inline-flex items-center space-x-1.5 text-xs text-zinc-400 hover:text-zinc-200 transition"
              >
                <Sliders className="w-3.5 h-3.5" />
                <span>Advanced Pipeline Settings & Duration</span>
                {showOptions ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
              </button>
            </div>

            {/* Collapsible Options Drawer */}
            {showOptions && (
              <div className="bg-zinc-900/90 border border-zinc-800 rounded-2xl p-5 text-left max-w-2xl mx-auto space-y-4 text-xs shadow-xl backdrop-blur-md">
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div>
                    <label className="text-zinc-400 font-semibold block mb-1">Clips Count</label>
                    <select
                      value={clipsCount}
                      onChange={(e) => setClipsCount(parseInt(e.target.value))}
                      className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-2 text-white"
                    >
                      <option value={2}>2 Clips</option>
                      <option value={4}>4 Clips (Recommended)</option>
                      <option value={5}>5 Clips</option>
                      <option value={8}>8 Clips</option>
                    </select>
                  </div>

                  <div>
                    <label className="text-zinc-400 font-semibold block mb-1">Min Duration (sec)</label>
                    <input
                      type="number"
                      value={minLen}
                      onChange={(e) => setMinLen(parseInt(e.target.value) || 15)}
                      className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-2 text-white"
                    />
                  </div>

                  <div>
                    <label className="text-zinc-400 font-semibold block mb-1">Max Duration (sec)</label>
                    <input
                      type="number"
                      value={maxLen}
                      onChange={(e) => setMaxLen(parseInt(e.target.value) || 35)}
                      className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-2 text-white"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
                  <div>
                    <label className="text-zinc-400 font-semibold block mb-1">Subtitle Style</label>
                    <select
                      value={template}
                      onChange={(e) => setTemplate(e.target.value)}
                      className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-2 text-white"
                    >
                      <option value="classic-white">Classic White (Yellow Highlight)</option>
                      <option value="yellow-pop">Yellow Pop (Vibrant)</option>
                      <option value="meme-bold">Meme Bold (Anton heavy font)</option>
                    </select>
                  </div>

                  <div>
                    <label className="text-zinc-400 font-semibold block mb-1">Stream Slice (Optional)</label>
                    <input
                      type="text"
                      placeholder="e.g. 00:05:00-00:15:00"
                      value={section}
                      onChange={(e) => setSection(e.target.value)}
                      className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-2 text-white font-mono"
                    />
                  </div>
                </div>

                <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pt-3 border-t border-zinc-800">
                  <label className="flex items-center space-x-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={fromMiddle}
                      onChange={(e) => setFromMiddle(e.target.checked)}
                      className="rounded bg-zinc-950 border-zinc-800 text-rose-500 focus:ring-rose-500/20"
                    />
                    <span className="text-zinc-300">
                      Focus on Middle Gameplay (skips long stream intros & ending chats)
                    </span>
                  </label>

                  <label className="flex items-center space-x-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={useLlm}
                      onChange={(e) => setUseLlm(e.target.checked)}
                      className="rounded bg-zinc-950 border-zinc-800 text-rose-500 focus:ring-rose-500/20"
                    />
                    <span className="text-zinc-300">AI Scoring (Gemini)</span>
                  </label>
                </div>
              </div>
            )}
          </form>

          {/* Compliance notice */}
          <div className="inline-flex items-center space-x-1.5 text-[11px] text-zinc-500">
            <Shield className="w-3.5 h-3.5" />
            <span>Only clip content you own or have permission to use.</span>
          </div>
        </section>

        {/* Past Jobs Switcher */}
        {pastJobs.length > 0 && (
          <div className="flex items-center justify-between bg-zinc-900/60 border border-zinc-800/80 rounded-xl px-4 py-2.5 text-xs">
            <div className="flex items-center space-x-2">
              <History className="w-4 h-4 text-zinc-400" />
              <span className="text-zinc-300 font-semibold">Jobs History:</span>
            </div>
            <select
              value={activeJobId || ''}
              onChange={(e) => {
                const jid = e.target.value;
                setActiveJobId(jid);
                const found = pastJobs.find((j) => j.id === jid);
                if (found) setCurrentJob(found);
                fetchClips(jid);
              }}
              className="bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-1.5 text-zinc-200 text-xs font-mono"
            >
              {pastJobs.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.id} - {j.status.toUpperCase()} ({new Date(j.created_at).toLocaleTimeString()})
                </option>
              ))}
            </select>
          </div>
        )}

        {/* Active Job Progress */}
        {currentJob && (
          <section>
            <JobProgress
              job={currentJob}
              onOpenLayoutEditor={() => setShowLayoutModal(true)}
              onReset={() => {
                setCurrentJob(null);
                setActiveJobId(null);
                setUrl('');
              }}
              onCancel={handleCancelJob}
            />
          </section>
        )}

        {/* Generated Clips Grid */}
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2">
              <Layers className="w-5 h-5 text-rose-500" />
              <h2 className="text-xl font-bold text-white tracking-wide">
                Generated Reels ({clips.length})
              </h2>
            </div>
            {clips.length > 0 && (
              <span className="text-xs text-zinc-400">
                1080x1920 Split-Screen • Ready for TikTok, Reels & Shorts
              </span>
            )}
          </div>

          {clips.length === 0 ? (
            <div className="bg-zinc-900/30 border border-zinc-800/60 rounded-2xl p-12 text-center space-y-3">
              <div className="w-12 h-12 rounded-full bg-zinc-800 flex items-center justify-center mx-auto text-zinc-500">
                <Play className="w-5 h-5" />
              </div>
              <h3 className="text-base font-semibold text-zinc-300">No clips ready yet</h3>
              <p className="text-xs text-zinc-500 max-w-sm mx-auto">
                Paste a video link above or select a past job from history to view finished short clips.
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
              {clips.map((clip) => (
                <ClipCard
                  key={clip.id}
                  clip={clip}
                  templates={templates}
                  onRerender={handleRerenderClip}
                />
              ))}
            </div>
          )}
        </section>
        </>
        )}
      </main>

      {/* Footer */}
      <footer className="border-t border-zinc-800 py-6 text-center text-xs text-zinc-600">
        <p>GTA Clipper • Autonomous Split-Screen Short Generator • Low-RAM CPU Engine</p>
      </footer>

      {/* Modals */}
      {showLayoutModal && currentJob && (
        <LayoutEditorModal
          job={currentJob}
          onClose={() => setShowLayoutModal(false)}
          onSaveLayout={handleSaveLayout}
        />
      )}

      {showSettingsModal && (
        <SettingsModal
          onClose={() => setShowSettingsModal(false)}
          geminiKey={geminiKey}
          onSaveGeminiKey={(k) => {
            setGeminiKey(k);
            localStorage.setItem('gemini_key', k);
          }}
          whisperModel={whisperModel}
          onChangeWhisperModel={(m) => {
            setWhisperModel(m);
            localStorage.setItem('whisper_model', m);
          }}
        />
      )}

      {showAdminModal && adminStats && (
        <AdminStatsModal
          isOpen={showAdminModal}
          onClose={() => setShowAdminModal(false)}
          stats={adminStats}
          onRefresh={fetchAdminStats}
          isLoading={isAdminLoading}
          initialTab={adminModalTab}
        />
      )}

      <VipUpgradeModal
        isOpen={showVipModal}
        onClose={() => setShowVipModal(false)}
        userId={getUserId()}
        isVip={vipStatus?.is_vip || false}
        vipDetails={vipStatus}
        onActivated={() => {
          fetchVipStatus();
          setShowVipModal(false);
        }}
      />
    </div>
  );
};
