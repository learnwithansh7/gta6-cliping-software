import React, { useState } from 'react';
import { Play, Download, RefreshCw, ChevronDown, ChevronUp, Sparkles, Volume2, Flame, Award, Sliders, Youtube, ExternalLink } from 'lucide-react';
import { Clip, Template } from '../types';

interface ClipCardProps {
  clip: Clip;
  templates: Template[];
  onRerender: (clipId: string, start: number, end: number, template: string) => Promise<void>;
  onUploadYouTube?: (clip: Clip) => void;
}

export const ClipCard: React.FC<ClipCardProps> = ({ clip, templates, onRerender, onUploadYouTube }) => {
  const [showBreakdown, setShowBreakdown] = useState(false);
  const [showTrimModal, setShowTrimModal] = useState(false);
  const [trimStart, setTrimStart] = useState(clip.start);
  const [trimEnd, setTrimEnd] = useState(clip.end);
  const [selectedTemplate, setSelectedTemplate] = useState(clip.template || 'classic-white');
  const [isRerendering, setIsRerendering] = useState(false);

  const handleRerenderSubmit = async () => {
    setIsRerendering(true);
    try {
      await onRerender(clip.id, Number(trimStart), Number(trimEnd), selectedTemplate);
      setShowTrimModal(false);
    } catch (err) {
      alert(`Re-render failed: ${err}`);
    } finally {
      setIsRerendering(false);
    }
  };

  const getScoreColor = (score: number) => {
    if (score >= 75) return 'from-emerald-500 to-teal-400 text-emerald-950';
    if (score >= 60) return 'from-amber-400 to-yellow-300 text-amber-950';
    return 'from-rose-500 to-pink-500 text-white';
  };

  return (
    <div className="bg-zinc-900 border border-zinc-800 rounded-2xl overflow-hidden shadow-xl flex flex-col hover:border-zinc-700 transition">
      {/* Top Header */}
      <div className="p-4 flex items-center justify-between border-b border-zinc-800">
        <div className="flex items-center space-x-2">
          <span className="font-meme text-lg text-white">REEL #{clip.index_num}</span>
          <span className="text-xs px-2 py-0.5 rounded bg-zinc-800 text-zinc-400 font-mono">
            {clip.duration.toFixed(1)}s
          </span>
        </div>

        {/* Viral Score Badge */}
        <div className={`px-2.5 py-1 rounded-full text-xs font-black uppercase tracking-wider bg-gradient-to-r shadow-md flex items-center space-x-1 ${getScoreColor(clip.score)}`}>
          <Flame className="w-3.5 h-3.5" />
          <span>{clip.score.toFixed(1)}/100</span>
        </div>
      </div>

      {/* 9:16 Video Player Container */}
      <div className="relative bg-black flex items-center justify-center overflow-hidden aspect-[9/16] max-h-[460px] mx-auto w-full group">
        <video
          src={clip.video_url}
          poster={clip.thumb_url}
          controls
          playsInline
          className="w-full h-full object-contain"
        />
      </div>

      {/* Card Body */}
      <div className="p-4 space-y-3 flex-1 flex flex-col justify-between">
        {/* Action captions preview */}
        {clip.action_captions && clip.action_captions.length > 0 && (
          <div className="flex flex-wrap gap-1.5 items-center">
            <span className="text-[10px] uppercase font-bold text-zinc-500">Meme Hooks:</span>
            {clip.action_captions.map((ac, i) => (
              <span
                key={i}
                className="text-[11px] font-black tracking-wider px-2 py-0.5 rounded bg-amber-500/10 border border-amber-500/30 text-amber-400"
              >
                {ac.text}
              </span>
            ))}
          </div>
        )}

        {/* Timestamps */}
        <div className="text-xs text-zinc-400 flex items-center justify-between font-mono">
          <span>Range: {clip.start.toFixed(1)}s - {clip.end.toFixed(1)}s</span>
          <span className="text-zinc-500">Template: {clip.template}</span>
        </div>

        {/* Score Breakdown Accordion Toggle */}
        <div className="border-t border-zinc-800/80 pt-3">
          <button
            onClick={() => setShowBreakdown(!showBreakdown)}
            className="w-full flex items-center justify-between text-xs text-zinc-400 hover:text-zinc-200 transition"
          >
            <span className="flex items-center space-x-1.5 font-medium">
              <Sparkles className="w-3.5 h-3.5 text-rose-400" />
              <span>Score Breakdown Signals</span>
            </span>
            {showBreakdown ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
          </button>

          {showBreakdown && (
            <div className="mt-3 p-3 rounded-xl bg-zinc-950 border border-zinc-800/80 space-y-2 text-xs">
              {clip.score_breakdown.audio && (
                <div className="flex items-center justify-between">
                  <span className="text-zinc-400 flex items-center space-x-1">
                    <Volume2 className="w-3 h-3 text-cyan-400" />
                    <span>Audio Loudness & Energy</span>
                  </span>
                  <span className="font-mono text-zinc-200">{clip.score_breakdown.audio.score}/100</span>
                </div>
              )}
              {clip.score_breakdown.hype && (
                <div className="flex flex-col space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="text-zinc-400 flex items-center space-x-1">
                      <Flame className="w-3 h-3 text-amber-400" />
                      <span>Hype Keywords</span>
                    </span>
                    <span className="font-mono text-zinc-200">{clip.score_breakdown.hype.score}/100</span>
                  </div>
                  {clip.score_breakdown.hype.words && clip.score_breakdown.hype.words.length > 0 && (
                    <div className="text-[10px] text-zinc-500">
                      Words: {clip.score_breakdown.hype.words.join(', ')}
                    </div>
                  )}
                </div>
              )}
              {clip.score_breakdown.hook && (
                <div className="flex items-center justify-between">
                  <span className="text-zinc-400 flex items-center space-x-1">
                    <Award className="w-3 h-3 text-rose-400" />
                    <span>Hook Quality</span>
                  </span>
                  <span className="font-mono text-zinc-200">{clip.score_breakdown.hook.score}/100</span>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Trim & Re-render Drawer */}
        {showTrimModal && (
          <div className="p-3 bg-zinc-950 border border-rose-900/50 rounded-xl space-y-3 mt-2 text-xs">
            <div className="flex items-center justify-between text-zinc-300 font-bold">
              <span>Trim & Change Template</span>
              <button
                onClick={() => setShowTrimModal(false)}
                className="text-zinc-500 hover:text-white"
              >
                ✕
              </button>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="text-[10px] uppercase font-bold text-zinc-500">Start (sec)</label>
                <input
                  type="number"
                  step="0.5"
                  value={trimStart}
                  onChange={(e) => setTrimStart(parseFloat(e.target.value) || 0)}
                  className="w-full bg-zinc-900 border border-zinc-800 rounded px-2 py-1 text-white text-xs"
                />
              </div>
              <div>
                <label className="text-[10px] uppercase font-bold text-zinc-500">End (sec)</label>
                <input
                  type="number"
                  step="0.5"
                  value={trimEnd}
                  onChange={(e) => setTrimEnd(parseFloat(e.target.value) || 0)}
                  className="w-full bg-zinc-900 border border-zinc-800 rounded px-2 py-1 text-white text-xs"
                />
              </div>
            </div>

            <div>
              <label className="text-[10px] uppercase font-bold text-zinc-500">Subtitle Template</label>
              <select
                value={selectedTemplate}
                onChange={(e) => setSelectedTemplate(e.target.value)}
                className="w-full bg-zinc-900 border border-zinc-800 rounded px-2 py-1 text-white text-xs mt-1"
              >
                {templates.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
            </div>

            <button
              onClick={handleRerenderSubmit}
              disabled={isRerendering}
              className="w-full py-1.5 px-3 rounded-lg bg-rose-600 hover:bg-rose-500 text-white font-bold transition flex items-center justify-center space-x-1.5"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${isRerendering ? 'animate-spin' : ''}`} />
              <span>{isRerendering ? 'Rendering...' : 'Confirm Re-render'}</span>
            </button>
          </div>
        )}

        {/* Action Buttons */}
        <div className="pt-2 space-y-2">
          <div className="flex items-center gap-2">
            <button
              onClick={() => setShowTrimModal(!showTrimModal)}
              className="flex-1 py-2 px-3 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-xs font-semibold flex items-center justify-center space-x-1.5 transition"
            >
              <Sliders className="w-3.5 h-3.5" />
              <span>Trim / Template</span>
            </button>

            <a
              href={clip.video_url}
              download={`gta_reel_${clip.index_num}.mp4`}
              className="py-2 px-3.5 rounded-xl bg-gradient-to-r from-rose-600 to-pink-600 hover:from-rose-500 hover:to-pink-500 text-white text-xs font-bold flex items-center justify-center space-x-1.5 shadow-lg shadow-rose-950/30 transition"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Download</span>
            </a>
          </div>

          {clip.youtube_url ? (
            <a
              href={clip.youtube_url}
              target="_blank"
              rel="noreferrer"
              className="w-full py-2 px-3 rounded-xl bg-emerald-950/70 border border-emerald-500/40 hover:bg-emerald-900/60 text-emerald-300 text-xs font-bold flex items-center justify-center space-x-1.5 transition"
            >
              <Youtube className="w-3.5 h-3.5 text-red-400" />
              <span>Uploaded • Watch on YouTube</span>
              <ExternalLink className="w-3 h-3" />
            </a>
          ) : (
            onUploadYouTube && (
              <button
                type="button"
                onClick={() => onUploadYouTube(clip)}
                className="w-full py-2 px-3 rounded-xl bg-red-600/90 hover:bg-red-500 text-white text-xs font-bold flex items-center justify-center space-x-1.5 transition shadow-lg shadow-red-950/30"
              >
                <Youtube className="w-3.5 h-3.5" />
                <span>Upload to YouTube Shorts</span>
              </button>
            )
          )}
        </div>
      </div>
    </div>
  );
};
