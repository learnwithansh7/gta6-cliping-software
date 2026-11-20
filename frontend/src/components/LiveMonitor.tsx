import React, { useState, useEffect } from 'react';
import { Radio, Play, Square, Zap, Sparkles, AlertCircle, Download, ExternalLink, Loader2, RefreshCw } from 'lucide-react';

interface ChartPoint {
  time: string;
  mps: number;
  baseline: number;
  is_spike: boolean;
}

interface ActiveJob {
  job_id: string;
  status: string;
  progress_msg: string;
  duration: number;
  trigger_type: string;
  started_at: number;
}

interface LiveClip {
  id: string;
  job_id: string;
  index_num: number;
  duration: number;
  score: number;
  video_url: string;
  thumb_url: string;
  srt_url: string;
  created_at: string;
  trigger_type: string;
  action_captions?: { text: string }[];
}

export const LiveMonitor: React.FC = () => {
  const [liveUrl, setLiveUrl] = useState('');
  const [sensitivity, setSensitivity] = useState(2.5);
  const [minGap, setMinGap] = useState(15.0);
  const [clipDuration, setClipDuration] = useState<number>(18.0);
  const [isActive, setIsActive] = useState(false);
  const [isClipping, setIsClipping] = useState(false);
  const [activeJobs, setActiveJobs] = useState<ActiveJob[]>([]);
  const [justTriggered, setJustTriggered] = useState(false);
  const [currentMps, setCurrentMps] = useState(0);
  const [baselineMps, setBaselineMps] = useState(2.0);
  const [chartData, setChartData] = useState<ChartPoint[]>([]);
  const [streamInfo, setStreamInfo] = useState<any>({});
  const [liveClips, setLiveClips] = useState<LiveClip[]>([]);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Poll live status every 1.5 seconds
  useEffect(() => {
    const fetchStatus = async () => {
      try {
        const res = await fetch('/api/live/status');
        if (!res.ok) return;
        const data = await res.json();
        setIsActive(data.is_active || false);
        setIsClipping(data.is_clipping || false);
        setActiveJobs(data.active_jobs || []);
        setCurrentMps(data.current_mps || 0);
        setBaselineMps(data.baseline_mps || 2.0);
        setChartData(data.chart_data || []);
        setStreamInfo(data.stream_info || {});
        setLiveClips(data.clips || []);
        if (data.is_active) {
          setErrorMsg(null);
        } else if (data.last_error) {
          setErrorMsg(data.last_error);
        }
      } catch (err) {
        // silent poll catch
      }
    };

    fetchStatus();
    const interval = setInterval(fetchStatus, 1500);
    return () => clearInterval(interval);
  }, []);

  const handleStart = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!liveUrl.trim()) return;
    setIsSubmitting(true);
    setErrorMsg(null);

    try {
      const res = await fetch('/api/live/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          url: liveUrl.trim(),
          sensitivity: Number(sensitivity),
          min_gap: Number(minGap),
          clip_duration: Number(clipDuration)
        })
      });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || 'Failed to start live monitor');
      }
      setIsActive(true);
    } catch (err: any) {
      setErrorMsg(err.message || 'Error starting live monitor');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleStop = async () => {
    try {
      await fetch('/api/live/stop', { method: 'POST' });
      setIsActive(false);
    } catch (err) {
      console.error(err);
    }
  };

  const handleClipNow = async () => {
    if (!isActive) return;
    try {
      setJustTriggered(true);
      setTimeout(() => setJustTriggered(false), 1500);

      const res = await fetch(`/api/live/clip-now?duration=${clipDuration}`, { method: 'POST' });
      if (!res.ok) {
        const err = await res.json();
        alert(err.detail || 'Failed to trigger clip');
      }
    } catch (err) {
      alert(`Clip trigger error: ${err}`);
    }
  };

  // SVG Chart calculation
  const maxMps = Math.max(10, ...chartData.map((d) => d.mps), baselineMps * 2);
  const chartHeight = 90;
  const chartWidth = 560;

  return (
    <div className="space-y-6">
      {/* Live Stream URL & Controls Card */}
      <div className="bg-zinc-900 border border-zinc-800 rounded-2xl p-6 shadow-xl space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-zinc-800/80 pb-4">
          <div className="flex items-center space-x-3">
            <div className={`p-2.5 rounded-xl flex items-center justify-center ${isActive ? 'bg-red-500/20 text-red-500 animate-pulse' : 'bg-zinc-800 text-zinc-400'}`}>
              <Radio className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <h2 className="text-lg font-bold text-white">Live Stream Auto-Clipper</h2>
                {isActive && (
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider bg-red-600 text-white animate-pulse">
                    LIVE MONITORING
                  </span>
                )}
              </div>
              <p className="text-xs text-zinc-400">
                Monitors active YouTube Live chat. When chat velocity explodes, the app automatically cuts the reel before the stream ends.
              </p>
            </div>
          </div>

          {/* Non-Blocking Multi-Cutting Button */}
          {isActive && (
            <button
              onClick={handleClipNow}
              className={`px-4 py-2 rounded-xl text-black font-extrabold text-xs tracking-wide shadow-lg flex items-center space-x-2 shrink-0 transition-all ${
                justTriggered
                  ? 'bg-emerald-400 shadow-emerald-950/40 scale-105'
                  : 'bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 shadow-amber-950/40 active:scale-95'
              }`}
            >
              {justTriggered ? (
                <>
                  <Sparkles className="w-4 h-4 text-black animate-bounce" />
                  <span>⚡ Moment Queued!</span>
                </>
              ) : (
                <>
                  <Zap className="w-4 h-4 fill-black" />
                  <span>⚡ Clip That Now! ({clipDuration}s)</span>
                </>
              )}
            </button>
          )}
        </div>

        {/* Form */}
        <form onSubmit={handleStart} className="space-y-3">
          <div className="flex flex-col sm:flex-row items-center gap-2 p-1.5 rounded-2xl bg-zinc-950 border border-zinc-800">
            <input
              type="text"
              placeholder="Paste active YouTube Live URL (e.g. https://www.youtube.com/live/...)..."
              value={liveUrl}
              onChange={(e) => setLiveUrl(e.target.value)}
              disabled={isActive}
              className="w-full px-4 py-2.5 bg-transparent text-white placeholder-zinc-500 text-xs focus:outline-none"
            />

            {isActive ? (
              <button
                type="button"
                onClick={handleStop}
                className="w-full sm:w-auto px-5 py-2.5 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-rose-400 font-bold text-xs tracking-wide border border-rose-900/50 flex items-center justify-center space-x-2 shrink-0 transition"
              >
                <Square className="w-3.5 h-3.5 fill-rose-400" />
                <span>Stop Monitor</span>
              </button>
            ) : (
              <button
                type="submit"
                disabled={isSubmitting}
                className="w-full sm:w-auto px-6 py-2.5 rounded-xl bg-gradient-to-r from-rose-600 to-pink-600 hover:from-rose-500 hover:to-pink-500 text-white font-bold text-xs tracking-wide flex items-center justify-center space-x-2 shrink-0 transition"
              >
                {isSubmitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-3.5 h-3.5 fill-white" />}
                <span>Start Live Monitor</span>
              </button>
            )}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-zinc-400 pt-1">
            <div className="flex items-center space-x-2">
              <span className="text-[11px] text-zinc-500">Spike Sensitivity:</span>
              <select
                value={sensitivity}
                onChange={(e) => setSensitivity(parseFloat(e.target.value))}
                disabled={isActive}
                className="bg-zinc-950 border border-zinc-800 rounded px-2 py-1 text-white text-[11px]"
              >
                <option value={2.0}>High (2.0x velocity spike)</option>
                <option value={2.5}>Medium (2.5x velocity - Recommended)</option>
                <option value={3.5}>Low (3.5x major hype only)</option>
              </select>
            </div>

            <div className="flex items-center space-x-2">
              <span className="text-[11px] text-zinc-500">Cooldown Gap:</span>
              <select
                value={minGap}
                onChange={(e) => setMinGap(parseFloat(e.target.value))}
                disabled={isActive}
                className="bg-zinc-950 border border-zinc-800 rounded px-2 py-1 text-white text-[11px]"
              >
                <option value={15.0}>⚡ 15s (Catch Every Spike)</option>
                <option value={30.0}>30s (Balanced)</option>
                <option value={60.0}>60s (Standard)</option>
              </select>
            </div>

            <div className="flex items-center space-x-2">
              <span className="text-[11px] text-zinc-500">Reel Length:</span>
              <select
                value={clipDuration}
                onChange={(e) => setClipDuration(parseFloat(e.target.value))}
                className="bg-zinc-950 border border-zinc-800 rounded px-2 py-1 text-white text-[11px]"
              >
                <option value={15.0}>⚡ 15s (Ultra-Fast Punchy)</option>
                <option value={18.0}>🔥 18s (Viral Sweet Spot - Recommended)</option>
                <option value={30.0}>🎬 30s (Story & Reaction)</option>
                <option value={45.0}>⏳ 45s (Extended Moment)</option>
                <option value={60.0}>⏱️ 60s (Full 1-Min Short)</option>
              </select>
            </div>

            <div className="text-[11px] text-zinc-500">
              Zero Google Cloud API keys needed • Works via real-time stream pulse
            </div>
          </div>
        </form>

        {errorMsg && (
          <div className="p-3 bg-rose-950/40 border border-rose-800/80 rounded-xl text-xs text-rose-300 flex items-center space-x-2">
            <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
            <span>{errorMsg}</span>
          </div>
        )}

        {/* Live Stream Telemetry & Velocity Chart */}
        {isActive && (
          <div className="bg-zinc-950 border border-zinc-800 rounded-xl p-4 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-800/60 pb-3 text-xs">
              <div>
                <span className="text-zinc-500 uppercase tracking-wider font-mono text-[10px] block">Stream Title</span>
                <span className="font-bold text-white text-sm line-clamp-1">{streamInfo.title || 'Live Stream Active'}</span>
              </div>
              <div className="flex items-center space-x-4 font-mono">
                <div>
                  <span className="text-zinc-500 text-[10px] block">CURRENT SPEED</span>
                  <span className="text-rose-400 font-bold text-base">{currentMps.toFixed(1)} <span className="text-xs text-zinc-500">msg/s</span></span>
                </div>
                <div>
                  <span className="text-zinc-500 text-[10px] block">BASELINE SPEED</span>
                  <span className="text-zinc-300 font-bold text-base">{baselineMps.toFixed(1)} <span className="text-xs text-zinc-500">msg/s</span></span>
                </div>
              </div>
            </div>

            {/* Velocity Pulse Chart */}
            <div className="space-y-1">
              <div className="flex justify-between items-center text-[10px] text-zinc-500 font-mono">
                <span>REAL-TIME CHAT VELOCITY (LAST 60s)</span>
                <span>PEAK: {maxMps.toFixed(1)} msg/s</span>
              </div>

              <div className="h-24 w-full bg-black/60 rounded-lg p-2 border border-zinc-800/60 flex items-end relative overflow-hidden">
                {/* Baseline threshold line */}
                <div
                  className="absolute w-full border-b border-dashed border-zinc-700 pointer-events-none"
                  style={{ bottom: `${(baselineMps / maxMps) * 100}%` }}
                />

                {chartData.length === 0 ? (
                  <div className="w-full text-center text-zinc-600 text-[11px] self-center">
                    Listening for chat messages...
                  </div>
                ) : (
                  <div className="w-full h-full flex items-end gap-1">
                    {chartData.map((pt, i) => {
                      const barHeight = Math.max(4, (pt.mps / maxMps) * 100);
                      const isHigh = pt.is_spike || pt.mps >= baselineMps * sensitivity;

                      return (
                        <div
                          key={i}
                          className="flex-1 rounded-t transition-all group relative"
                          style={{
                            height: `${barHeight}%`,
                            backgroundColor: isHigh ? '#f43f5e' : '#3f3f46'
                          }}
                        >
                          {/* Tooltip on hover */}
                          <div className="opacity-0 group-hover:opacity-100 absolute bottom-full mb-1 left-1/2 -translate-x-1/2 bg-zinc-900 border border-zinc-700 text-white text-[10px] px-1.5 py-0.5 rounded pointer-events-none z-10 whitespace-nowrap">
                            {pt.time}: {pt.mps} mps
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Auto-Generated Live Reels Feed */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <Sparkles className="w-5 h-5 text-amber-400" />
            <h3 className="text-lg font-bold text-white">Live Clips Captured ({liveClips.length})</h3>
          </div>
          {activeJobs.length > 0 && (
            <div className="flex items-center space-x-2 px-3 py-1 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-400 text-xs font-bold animate-pulse">
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
              <span>Cutting {activeJobs.length} Reel{activeJobs.length > 1 ? 's' : ''} in Background...</span>
            </div>
          )}
        </div>

        {liveClips.length === 0 && activeJobs.length === 0 ? (
          <div className="bg-zinc-900/30 border border-zinc-800/60 rounded-2xl p-8 text-center space-y-2">
            <p className="text-xs text-zinc-400">
              No live clips captured yet. When a chat spike occurs or when you click "⚡ Clip That Now", your reel will appear here automatically ready to download and post!
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {/* Active / Rotating In-Progress Cards */}
            {activeJobs.map((job) => (
              <div
                key={job.job_id}
                className="bg-zinc-900 border-2 border-amber-500/60 rounded-2xl overflow-hidden shadow-2xl flex flex-col relative"
              >
                <div className="p-3.5 flex items-center justify-between border-b border-zinc-800 text-xs bg-amber-500/10">
                  <div className="flex items-center space-x-1.5">
                    <span className="font-meme text-amber-300">LIVE REEL IN PROGRESS</span>
                    <span className="text-[10px] px-1.5 py-0.5 rounded bg-zinc-800 text-amber-400 font-mono font-bold">
                      {job.duration}s
                    </span>
                  </div>
                  <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30 flex items-center space-x-1">
                    <Loader2 className="w-2.5 h-2.5 animate-spin text-amber-300" />
                    <span>{job.trigger_type === 'manual' ? 'MANUAL' : 'CHAT SPIKE'}</span>
                  </span>
                </div>

                <div className="relative bg-zinc-950 flex flex-col items-center justify-center p-8 aspect-[9/16] max-h-[420px] w-full space-y-5">
                  <div className="relative flex items-center justify-center">
                    <div className="w-16 h-16 rounded-full border-4 border-amber-500/20 border-t-amber-400 animate-spin" />
                    <Zap className="w-7 h-7 text-amber-400 absolute fill-amber-400 animate-pulse" />
                  </div>

                  <div className="text-center px-4 space-y-1.5">
                    <span className="text-xs font-bold text-white block">
                      Cutting Vertical Reel
                    </span>
                    <span className="text-[11px] text-amber-300 font-mono block">
                      {job.progress_msg || 'Buffering live stream...'}
                    </span>
                    <span className="text-[10px] text-zinc-500 font-mono block pt-1">
                      Multi-Cutting Engine • 1080x1920
                    </span>
                  </div>
                </div>

                <div className="p-3.5 flex items-center justify-between border-t border-zinc-800 text-[11px] text-zinc-400 bg-zinc-950/60">
                  <span className="flex items-center space-x-1.5">
                    <Loader2 className="w-3 h-3 animate-spin text-amber-400" />
                    <span className="text-amber-300/90 font-mono">Rendering short...</span>
                  </span>
                  <span className="font-mono text-zinc-500 font-bold">{job.duration}s target</span>
                </div>
              </div>
            ))}

            {/* Completed Live Reels */}
            {liveClips.map((c) => (
              <div key={c.id} className="bg-zinc-900 border border-zinc-800 rounded-2xl overflow-hidden shadow-xl flex flex-col hover:border-zinc-700 transition">
                <div className="p-3.5 flex items-center justify-between border-b border-zinc-800 text-xs">
                  <div className="flex items-center space-x-1.5">
                    <span className="font-meme text-white">LIVE REEL #{c.index_num}</span>
                    <span className="text-[10px] px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-400 font-mono">
                      {c.duration}s
                    </span>
                  </div>
                  <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30">
                    {c.trigger_type === 'manual' ? 'MANUAL' : 'CHAT SPIKE'}
                  </span>
                </div>

                <div className="relative bg-black flex items-center justify-center overflow-hidden aspect-[9/16] max-h-[420px] mx-auto w-full">
                  <video
                    src={c.video_url}
                    poster={c.thumb_url}
                    controls
                    playsInline
                    className="w-full h-full object-contain"
                  />
                </div>

                <div className="p-3.5 flex items-center justify-between border-t border-zinc-800">
                  <span className="text-xs text-zinc-500 font-mono">Time: {c.created_at}</span>
                  <a
                    href={c.video_url}
                    download={`live_reel_${c.index_num}.mp4`}
                    className="py-1.5 px-3 rounded-xl bg-gradient-to-r from-rose-600 to-pink-600 hover:from-rose-500 hover:to-pink-500 text-white text-xs font-bold flex items-center space-x-1 shadow-md transition"
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>Download</span>
                  </a>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
