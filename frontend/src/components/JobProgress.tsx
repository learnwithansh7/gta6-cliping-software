import React, { useEffect, useRef } from 'react';
import { Loader2, CheckCircle2, AlertTriangle, Terminal, Video, Scissors, FileText, Sparkles, XCircle } from 'lucide-react';
import { Job } from '../types';

interface JobProgressProps {
  job: Job;
  onOpenLayoutEditor?: () => void;
  onReset?: () => void;
  onCancel?: () => void;
}

const STAGES = [
  { key: 'downloading', label: 'Download / Ingest', icon: Video, range: [0, 10] },
  { key: 'transcribing', label: 'Audio & Speech Transcription', icon: FileText, range: [10, 35] },
  { key: 'layout', label: 'Facecam & Gameplay Layout', icon: Sparkles, range: [35, 45] },
  { key: 'scoring', label: 'Virality Scoring & Windows', icon: Scissors, range: [45, 75] },
  { key: 'captions', label: 'Highlight Captions & Subtitles', icon: FileText, range: [75, 85] },
  { key: 'rendering', label: '1080x1920 Split-Screen Render', icon: Video, range: [85, 100] },
];

export const JobProgress: React.FC<JobProgressProps> = ({ job, onOpenLayoutEditor, onReset, onCancel }) => {
  const logContainerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (logContainerRef.current) {
      logContainerRef.current.scrollTop = logContainerRef.current.scrollHeight;
    }
  }, [job.log_lines?.length]);

  const isFailed = job.status === 'failed';
  const isDone = job.status === 'done';
  const isCancelled = job.stage === 'Cancelled' || job.error?.includes('Cancelled');

  return (
    <div className="bg-zinc-900 border border-zinc-800 rounded-2xl p-6 shadow-xl space-y-6">
      {/* Title & Status */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-zinc-800/80 pb-4">
        <div>
          <div className="flex items-center space-x-2">
            <span className="text-xs uppercase font-mono tracking-wider px-2 py-0.5 rounded bg-zinc-800 text-zinc-300">
              JOB ID: {job.id}
            </span>
            <span className="text-xs text-zinc-500 font-mono">
              {new Date(job.created_at).toLocaleTimeString()}
            </span>
          </div>
          <h2 className="text-xl font-bold text-white mt-1">
            {job.metadata?.title || (isCancelled ? 'Job Cancelled' : isFailed ? 'Processing Interrupted' : 'Processing Video Content...')}
          </h2>
        </div>

        <div className="flex items-center space-x-3">
          {job.metadata?.layout?.facecam_box && (
            <button
              onClick={onOpenLayoutEditor}
              className="px-3 py-1.5 text-xs font-semibold rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-200 border border-zinc-700 transition flex items-center space-x-1.5"
            >
              <span>View / Adjust Layout</span>
            </button>
          )}

          {/* Stop / Cancel button for active or queued jobs */}
          {!isDone && !isFailed && onCancel && (
            <button
              onClick={onCancel}
              className="px-3 py-1.5 text-xs font-semibold rounded-lg bg-rose-950/70 hover:bg-rose-900 text-rose-300 hover:text-white border border-rose-800 transition flex items-center space-x-1.5 shadow-sm"
              title="Stop and cancel this job"
            >
              <XCircle className="w-3.5 h-3.5 text-rose-400" />
              <span>{job.status === 'queued' ? 'Cancel Queue' : 'Stop Job'}</span>
            </button>
          )}

          <div className={`px-3 py-1.5 rounded-lg text-xs font-bold tracking-wide uppercase flex items-center space-x-1.5 ${
            isCancelled
              ? 'bg-zinc-800 text-zinc-300 border border-zinc-700'
              : isFailed
              ? 'bg-rose-950 text-rose-400 border border-rose-800'
              : isDone
              ? 'bg-emerald-950 text-emerald-400 border border-emerald-800'
              : job.status === 'queued'
              ? 'bg-amber-950 text-amber-400 border border-amber-800'
              : 'bg-indigo-950 text-indigo-400 border border-indigo-800'
          }`}>
            {!isDone && !isFailed && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
            {isDone && <CheckCircle2 className="w-3.5 h-3.5" />}
            {isFailed && <AlertTriangle className="w-3.5 h-3.5" />}
            <span>
              {isCancelled
                ? 'CANCELLED'
                : isFailed
                ? 'FAILED'
                : job.status === 'queued'
                ? `In Queue (Position #${job.queue_position || 1})`
                : job.stage || job.status}
            </span>
          </div>
        </div>
      </div>

      {/* Main Progress Bar */}
      <div className="space-y-2">
        <div className="flex justify-between items-center text-xs">
          <span className="text-zinc-400 font-medium">
            {isCancelled ? (
              <span className="flex items-center space-x-1.5 text-zinc-400 font-semibold">
                <XCircle className="w-3.5 h-3.5 text-zinc-400" />
                <span>Job Cancelled by User</span>
              </span>
            ) : isFailed ? (
              <span className="flex items-center space-x-1.5 text-rose-400 font-semibold">
                <AlertTriangle className="w-3.5 h-3.5 text-rose-400" />
                <span>Job Failed / Stopped</span>
              </span>
            ) : job.status === 'queued' ? (
              <span className="flex items-center space-x-1.5 text-amber-400 font-semibold animate-pulse">
                <Loader2 className="w-3.5 h-3.5 animate-spin text-amber-400" />
                <span>
                  {job.queue_position && job.queue_position > 1
                    ? `Waiting in queue (#${job.queue_position}) — starts in ~${(job.queue_position - 1) * 20}s`
                    : 'Next in queue — Video download starting in ~5s...'}
                </span>
              </span>
            ) : job.progress === 0 && !isDone && !isFailed ? (
              <span className="flex items-center space-x-1.5 text-amber-300">
                <Loader2 className="w-3 h-3 animate-spin text-amber-400" />
                <span>Connecting to video source & starting download...</span>
              </span>
            ) : (
              'Overall Progress'
            )}
          </span>
          <div className="flex items-center space-x-2">
            {!isDone && !isFailed && onCancel && (
              <button
                onClick={onCancel}
                className="text-[11px] text-rose-400 hover:text-rose-300 hover:underline font-mono"
              >
                [Stop / Cancel]
              </button>
            )}
            <span className="font-mono font-bold text-rose-400 text-sm">
              {isCancelled
                ? 'Cancelled'
                : isFailed
                ? 'Failed'
                : job.status === 'queued'
                ? `Queue #${job.queue_position || 1}`
                : job.progress === 0 && !isDone && !isFailed
                ? 'Starting...'
                : `${job.progress}%`}
            </span>
          </div>
        </div>
        <div className="h-3 w-full bg-zinc-950 rounded-full overflow-hidden p-0.5 border border-zinc-800">
          <div
            className={`h-full rounded-full transition-all duration-300 shadow-lg ${
              isCancelled
                ? 'bg-zinc-700 w-full'
                : isFailed
                ? 'bg-rose-600 shadow-rose-900/50 w-full'
                : (job.progress === 0 || job.status === 'queued') && !isDone
                ? 'w-24 animate-pulse bg-gradient-to-r from-rose-600 via-pink-600 to-amber-500 shadow-rose-600/30'
                : 'bg-gradient-to-r from-rose-600 via-pink-600 to-amber-500 shadow-rose-600/30'
            }`}
            style={{ width: isFailed || isCancelled ? '100%' : job.progress > 0 ? `${job.progress}%` : undefined }}
          />
        </div>
      </div>

      {/* Error Callout when Job Failed or Cancelled */}
      {isFailed && (
        <div className={`border rounded-xl p-4 text-xs space-y-3 ${
          isCancelled ? 'bg-zinc-950/80 border-zinc-800 text-zinc-300' : 'bg-rose-950/40 border-rose-800/80 text-rose-300'
        }`}>
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-start space-x-2.5">
              {isCancelled ? (
                <XCircle className="w-5 h-5 text-zinc-400 shrink-0 mt-0.5" />
              ) : (
                <AlertTriangle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
              )}
              <div>
                <h4 className="font-bold text-white text-sm">
                  {isCancelled ? 'Job Stopped & Cancelled' : 'Job Failed'}
                </h4>
                <p className="mt-1 leading-relaxed text-zinc-300">
                  {job.error || (isCancelled ? 'This job was cancelled by user request.' : 'The job was stopped before finishing.')}
                </p>
              </div>
            </div>
            {onReset && (
              <button
                onClick={onReset}
                className="shrink-0 px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-500 text-white font-semibold text-xs transition shadow-md flex items-center space-x-1"
              >
                <span>Try Another Video</span>
              </button>
            )}
          </div>

          {job.error && (job.error.includes('bot') || job.error.includes('traffic') || job.error.includes('Sign in')) && (
            <div className="bg-black/50 rounded-lg p-3 text-zinc-300 border border-rose-900/40 space-y-1.5">
              <p className="text-amber-300 font-semibold flex items-center space-x-1.5">
                <span>⚠️ Why did this happen?</span>
              </p>
              <p className="text-zinc-300 text-[11px] leading-relaxed">
                Over 115 video download requests were submitted from the WhatsApp community in 2 hours. YouTube has placed a temporary anti-bot traffic limit on this server's IP address.
              </p>
              <div className="text-zinc-400 text-[11px] pt-1">
                <strong>What you can do:</strong>
                <ul className="list-disc list-inside mt-1 space-y-0.5">
                  <li>Try another video link or live stream link.</li>
                  <li>Wait 15–30 minutes for YouTube’s IP rate limit to cool down.</li>
                  <li>Or test immediately using the <span className="text-rose-300 font-semibold">Cached Local Stream Slice</span> link above!</li>
                </ul>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Stage Stepper */}
      <div className="grid grid-cols-2 md:grid-cols-6 gap-2">
        {STAGES.map((s, idx) => {
          const isCurrent = job.progress >= s.range[0] && job.progress < s.range[1] && !isDone && !isFailed;
          const isPassed = job.progress >= s.range[1] || isDone;

          return (
            <div
              key={s.key}
              className={`p-2.5 rounded-xl border text-xs flex flex-col items-start justify-between space-y-2 transition-all ${
                isCurrent
                  ? 'bg-rose-950/30 border-rose-500/50 text-rose-300'
                  : isPassed
                  ? 'bg-zinc-800/40 border-zinc-800 text-zinc-300'
                  : 'bg-zinc-950/40 border-zinc-900 text-zinc-600'
              }`}
            >
              <div className="flex items-center space-x-1.5 w-full">
                <span className="font-mono font-bold text-[10px] opacity-70">0{idx + 1}</span>
                {isPassed ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 ml-auto" />
                ) : isCurrent ? (
                  <Loader2 className="w-3.5 h-3.5 text-rose-400 animate-spin ml-auto" />
                ) : null}
              </div>
              <span className="font-medium line-clamp-2 leading-tight">{s.label}</span>
            </div>
          );
        })}
      </div>

      {/* Live Log Terminal */}
      <div className="bg-black/80 rounded-xl border border-zinc-800/80 p-3 font-mono text-xs text-zinc-300 overflow-hidden">
        <div className="flex items-center justify-between pb-2 mb-2 border-b border-zinc-800 text-zinc-500 text-[11px]">
          <div className="flex items-center space-x-1.5">
            <Terminal className="w-3.5 h-3.5 text-zinc-400" />
            <span>PIPELINE LOGS</span>
          </div>
          <span>{job.log_lines?.length || 0} events</span>
        </div>
        <div ref={logContainerRef} className="max-h-40 overflow-y-auto space-y-1 text-[11px] pr-2 scrollbar-thin">
          {job.log_lines?.map((line, idx) => (
            <div key={idx} className="flex items-start space-x-2 leading-relaxed">
              <span className="text-zinc-600 select-none">{idx + 1}</span>
              <span className="text-zinc-300">{line}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
